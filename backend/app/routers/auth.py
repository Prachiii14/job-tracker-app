import logging
from collections.abc import Callable
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import config, mailer
from ..database import get_db
from ..deps import get_current_user
from ..events import record
from ..models import PasswordReset, User, utcnow
from ..schemas import ForgotIn, LoginIn, RegisterIn, ResetIn, TokenOut, UserOut
from ..security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    hash_reset_token,
    is_expired,
    new_reset_token,
    verify_password,
)

log = logging.getLogger("jobtracker")
MAX_ACTIVE_RESETS = 5
Mailer = Callable[[str, str, str], None]


def get_mailer() -> Mailer:
    """Sends real email when SMTP_* is set. Otherwise the reset link is printed in the server window (local testing)."""
    if mailer.is_configured():
        return mailer.send_text

    def to_console(to: str, subject: str, body: str) -> None:
        log.warning("SMTP is not set up, so no email was sent. Message for %s:\n%s\n%s", to, subject, body)
        print(f"\n--- EMAIL (not sent, SMTP not configured) to {to}\n{subject}\n{body}\n---", flush=True)

    return to_console


def _send_safely(send: Mailer, to: str, subject: str, body: str) -> None:
    try:
        send(to, subject, body)
    except Exception:  # never reveal to the caller whether an address exists, even when mail fails
        log.exception("Could not send a password reset email")

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == data.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    user = User(email=data.email, name=data.name, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # two sign-ups with the same email at the same moment
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    record(db, user.id, "signup")
    db.commit()
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email))
    # Always run a hash check so an unknown email takes as long as a wrong password.
    valid = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    record(db, user.id, "login")
    db.commit()
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


FORGOT_REPLY = {"detail": "If an account with that email exists, a reset link has been sent. It works for {m} minutes."}


@router.post("/forgot-password")
def forgot_password(
    data: ForgotIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    send: Mailer = Depends(get_mailer),
):
    """Always gives the same answer, so nobody can use this to find out which emails have accounts."""
    reply = {"detail": FORGOT_REPLY["detail"].format(m=config.RESET_MINUTES)}
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None:
        return reply
    now = utcnow()
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.expires_at <= now))
    active = db.scalar(select(func.count()).select_from(PasswordReset).where(PasswordReset.user_id == user.id)) or 0
    if active >= MAX_ACTIVE_RESETS:  # stops someone from filling an inbox
        db.commit()
        return reply
    token, token_hash = new_reset_token()
    db.add(PasswordReset(user_id=user.id, token_hash=token_hash, expires_at=now + timedelta(minutes=config.RESET_MINUTES)))
    db.commit()
    link = f"{config.FRONTEND_URL}/?reset={token}"
    body = (
        f"Hi {user.name},\n\nOpen this link to choose a new password:\n{link}\n\n"
        f"It works once and expires in {config.RESET_MINUTES} minutes. If you did not ask for it, ignore this email."
    )
    background.add_task(_send_safely, send, user.email, "Reset your Job Tracker password", body)
    return reply


@router.post("/reset-password")
def reset_password(data: ResetIn, db: Session = Depends(get_db)):
    row = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == hash_reset_token(data.token)))
    if row is None or is_expired(row.expires_at):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This reset link is invalid or has expired. Ask for a new one.")
    user = db.get(User, row.user_id)
    if user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This reset link is invalid or has expired. Ask for a new one.")
    user.password_hash = hash_password(data.password)
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))  # every link, so none can be reused
    db.commit()
    return {"detail": "Password changed. You can log in now."}