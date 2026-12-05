"""Admin usage panel. Shows who uses the app and how much, never anyone's notes, job descriptions or resume."""
from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..analytics import ACTIVITY_KINDS, UsageRow, UserRow, compute_overview
from ..database import get_db
from ..deps import require_admin
from ..models import Application, Feedback, UsageEvent, User
from ..schemas import FeedbackHandled

router = APIRouter(prefix="/admin", tags=["admin"])


def _utc(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; they are stored in UTC, so mark them as such."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


@router.get("/overview")
def overview(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    today = datetime.now(timezone.utc).date()
    cutoff = datetime.combine(today - timedelta(days=60), time.min, tzinfo=timezone.utc)

    users = [UserRow(i, _utc(c)) for i, c in db.execute(select(User.id, User.created_at)).all()]
    events = [
        UsageRow(uid, kind, _utc(at))
        for uid, kind, at in db.execute(
            select(UsageEvent.user_id, UsageEvent.kind, UsageEvent.at).where(UsageEvent.at >= cutoff)
        ).all()
    ]
    feature_counts = dict(db.execute(select(UsageEvent.kind, func.count()).group_by(UsageEvent.kind)).all())
    total_applications = db.scalar(select(func.count()).select_from(Application)) or 0

    return compute_overview(users, events, feature_counts, total_applications, today)


@router.get("/users")
def users(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    app_counts = dict(db.execute(select(Application.user_id, func.count()).group_by(Application.user_id)).all())
    last_active = dict(
        db.execute(
            select(UsageEvent.user_id, func.max(UsageEvent.at))
            .where(UsageEvent.kind.in_(ACTIVITY_KINDS))
            .group_by(UsageEvent.user_id)
        ).all()
    )
    login_counts = dict(
        db.execute(select(UsageEvent.user_id, func.count()).where(UsageEvent.kind == "login").group_by(UsageEvent.user_id)).all()
    )
    rows = db.scalars(select(User).order_by(User.created_at.desc(), User.id.desc()))
    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "joined": _utc(u.created_at),
            "last_active": _utc(last_active.get(u.id)),
            "applications": app_counts.get(u.id, 0),
            "logins": login_counts.get(u.id, 0),
            "is_admin": u.is_admin,
        }
        for u in rows
    ]


@router.get("/feedback")
def feedback_list(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    """Feedback that users chose to send. Newest first, with the sender's name and email."""
    rows = db.execute(
        select(Feedback, User.name, User.email)
        .join(User, User.id == Feedback.user_id, isouter=True)
        .order_by(Feedback.created_at.desc(), Feedback.id.desc())
        .limit(500)
    ).all()
    return [
        {
            "id": f.id,
            "category": f.category,
            "rating": f.rating,
            "message": f.message,
            "handled": f.handled,
            "created_at": _utc(f.created_at),
            "name": name,
            "email": email,
        }
        for f, name, email in rows
    ]


@router.patch("/feedback/{feedback_id}")
def feedback_mark(
    feedback_id: int,
    body: FeedbackHandled,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    f = db.get(Feedback, feedback_id)
    if f is None:
        raise HTTPException(404, "Feedback not found")
    f.handled = body.handled
    db.commit()
    return {"id": f.id, "handled": f.handled}