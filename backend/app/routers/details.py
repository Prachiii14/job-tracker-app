"""Interview rounds and contacts (per application) and saved resume versions (per user)."""
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Application, Contact, InterviewRound, ResumeVersion, User
from ..schemas import (
    ContactCreate,
    ContactOut,
    ContactUpdate,
    ResumeIn,
    ResumeOut,
    ResumeUpdate,
    RoundCreate,
    RoundOut,
    RoundUpdate,
)

router = APIRouter(tags=["details"])

MAX_ROUNDS = 30
MAX_CONTACTS = 20
MAX_RESUMES = 10


def _owned_application(db: Session, user: User, app_id: int) -> Application:
    app = db.scalar(select(Application).where(Application.id == app_id, Application.user_id == user.id))
    if app is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return app


def _owned_child(db: Session, user: User, model, app_id: int, item_id: int):
    """A round or contact, only when both it and its application belong to this user."""
    item = db.scalar(
        select(model)
        .join(Application, Application.id == model.application_id)
        .where(model.id == item_id, model.application_id == app_id, Application.user_id == user.id)
    )
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    return item


def _count(db: Session, model, column, value) -> int:
    return db.scalar(select(func.count()).select_from(model).where(column == value)) or 0


# ---------- interview rounds ----------

@router.get("/applications/{app_id}/rounds", response_model=list[RoundOut])
def list_rounds(app_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _owned_application(db, user, app_id).rounds


@router.post("/applications/{app_id}/rounds", response_model=RoundOut, status_code=status.HTTP_201_CREATED)
def add_round(app_id: int, data: RoundCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    app = _owned_application(db, user, app_id)
    if _count(db, InterviewRound, InterviewRound.application_id, app.id) >= MAX_ROUNDS:
        raise HTTPException(422, f"At most {MAX_ROUNDS} rounds per application")
    item = InterviewRound(application_id=app.id, **data.model_dump())
    db.add(item)
    db.commit()
    return item


@router.patch("/applications/{app_id}/rounds/{round_id}", response_model=RoundOut)
def update_round(
    app_id: int, round_id: int, data: RoundUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    item = _owned_child(db, user, InterviewRound, app_id, round_id)
    values = data.model_dump(exclude_unset=True)
    if values.get("round_type") is None:
        values.pop("round_type", None)  # the type can be changed but never emptied
    if values.get("outcome") is None:
        values.pop("outcome", None)
    for key, value in values.items():
        setattr(item, key, (value.strip() or None) if isinstance(value, str) and key in ("questions", "learnings") else value)
    db.commit()
    return item


@router.delete("/applications/{app_id}/rounds/{round_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_round(app_id: int, round_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.delete(_owned_child(db, user, InterviewRound, app_id, round_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- contacts ----------

@router.get("/applications/{app_id}/contacts", response_model=list[ContactOut])
def list_contacts(app_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _owned_application(db, user, app_id).contacts


@router.post("/applications/{app_id}/contacts", response_model=ContactOut, status_code=status.HTTP_201_CREATED)
def add_contact(app_id: int, data: ContactCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    app = _owned_application(db, user, app_id)
    if _count(db, Contact, Contact.application_id, app.id) >= MAX_CONTACTS:
        raise HTTPException(422, f"At most {MAX_CONTACTS} contacts per application")
    item = Contact(application_id=app.id, **data.model_dump())
    db.add(item)
    db.commit()
    return item


@router.patch("/applications/{app_id}/contacts/{contact_id}", response_model=ContactOut)
def update_contact(
    app_id: int, contact_id: int, data: ContactUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    item = _owned_child(db, user, Contact, app_id, contact_id)
    values = data.model_dump(exclude_unset=True)
    if values.get("name") is None:
        values.pop("name", None)
    for key, value in values.items():
        setattr(item, key, value)
    db.commit()
    return item


@router.delete("/applications/{app_id}/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contact(app_id: int, contact_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.delete(_owned_child(db, user, Contact, app_id, contact_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- resume versions ----------

def _owned_resume(db: Session, user: User, resume_id: int) -> ResumeVersion:
    item = db.scalar(select(ResumeVersion).where(ResumeVersion.id == resume_id, ResumeVersion.user_id == user.id))
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resume not found")
    return item


@router.get("/resumes", response_model=list[ResumeOut])
def list_resumes(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return list(db.scalars(select(ResumeVersion).where(ResumeVersion.user_id == user.id).order_by(ResumeVersion.name, ResumeVersion.id)))


@router.post("/resumes", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
def add_resume(data: ResumeIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if _count(db, ResumeVersion, ResumeVersion.user_id, user.id) >= MAX_RESUMES:
        raise HTTPException(422, f"You can save at most {MAX_RESUMES} resumes")
    item = ResumeVersion(user_id=user.id, **data.model_dump())
    db.add(item)
    db.commit()
    return item


@router.patch("/resumes/{resume_id}", response_model=ResumeOut)
def update_resume(resume_id: int, data: ResumeUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = _owned_resume(db, user, resume_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(item, key, value)
    db.commit()
    return item


@router.delete("/resumes/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.delete(_owned_resume(db, user, resume_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)