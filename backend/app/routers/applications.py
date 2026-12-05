from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..events import record
from ..logic import STATUSES, reminder_state, reorder_column
from ..models import Application, ApplicationEvent, User
from ..schemas import (
    ApplicationCreate,
    ApplicationDetail,
    ApplicationOut,
    ApplicationUpdate,
    MoveIn,
)

router = APIRouter(tags=["applications"])


def _out(app: Application) -> ApplicationOut:
    out = ApplicationOut.model_validate(app)
    out.reminder_state = reminder_state(app.reminder_date, date.today())
    return out


def _get_owned(db: Session, user: User, app_id: int) -> Application:
    """Fetch an application only if it belongs to this user (404 otherwise, never 403)."""
    app = db.scalar(select(Application).where(Application.id == app_id, Application.user_id == user.id))
    if app is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return app


def _column(db: Session, user: User, column: str) -> list[Application]:
    return list(
        db.scalars(
            select(Application)
            .where(Application.user_id == user.id, Application.status == column)
            .order_by(Application.position, Application.id)
        )
    )


@router.get("/applications", response_model=list[ApplicationOut])
def list_applications(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    apps = db.scalars(
        select(Application).where(Application.user_id == user.id).order_by(Application.status, Application.position, Application.id)
    )
    return [_out(a) for a in apps]


@router.post("/applications", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def create_application(data: ApplicationCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    values = data.model_dump()
    if values["status"] == "applied" and not values.get("applied_date"):
        values["applied_date"] = date.today()
    count = db.scalar(
        select(func.count()).select_from(Application).where(Application.user_id == user.id, Application.status == data.status)
    )
    app = Application(user_id=user.id, position=count or 0, **values)
    app.events.append(ApplicationEvent(from_status=None, to_status=data.status))
    db.add(app)
    record(db, user.id, "application_created")
    db.commit()
    return _out(app)


@router.get("/applications/{app_id}", response_model=ApplicationDetail)
def get_application(app_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    app = _get_owned(db, user, app_id)
    detail = ApplicationDetail.model_validate(app)
    detail.reminder_state = reminder_state(app.reminder_date, date.today())
    return detail


@router.patch("/applications/{app_id}", response_model=ApplicationOut)
def update_application(
    app_id: int, data: ApplicationUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    app = _get_owned(db, user, app_id)
    changes = data.model_dump(exclude_unset=True)
    for required in ("company", "role"):  # these may not be cleared
        if required in changes and changes[required] is None:
            raise HTTPException(422, f"{required} must not be empty")
    for field, value in changes.items():
        setattr(app, field, value)
    db.commit()
    return _out(app)


@router.delete("/applications/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(app_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    app = _get_owned(db, user, app_id)
    old_status = app.status
    db.delete(app)
    db.flush()
    for index, item in enumerate(_column(db, user, old_status)):  # close the gap
        item.position = index
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/applications/{app_id}/move", response_model=ApplicationOut)
def move_application(
    app_id: int, data: MoveIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    """Drop a card at `position` in column `status` (this is what drag-and-drop calls)."""
    app = _get_owned(db, user, app_id)
    old_status = app.status

    if data.status != old_status:
        app.events.append(ApplicationEvent(from_status=old_status, to_status=data.status))
        app.status = data.status
        if data.status == "applied" and app.applied_date is None:
            app.applied_date = date.today()
        db.flush()

    target = _column(db, user, data.status)
    by_id = {a.id: a for a in target}
    new_order = reorder_column([a.id for a in target], app.id, data.position)
    for index, item_id in enumerate(new_order):
        by_id.get(item_id, app).position = index

    if old_status != data.status:
        for index, item in enumerate(_column(db, user, old_status)):
            item.position = index

    record(db, user.id, "application_moved")
    db.commit()
    return _out(app)


@router.get("/reminders", response_model=list[ApplicationOut])
def reminders(days: int = 14, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Overdue, due-today and upcoming (within `days`) reminders for open applications."""
    days = max(0, min(days, 365))
    limit = date.today() + timedelta(days=days)
    apps = db.scalars(
        select(Application)
        .where(
            Application.user_id == user.id,
            Application.reminder_date.is_not(None),
            Application.reminder_date <= limit,
            Application.status.in_([s for s in STATUSES if s != "rejected"]),
        )
        .order_by(Application.reminder_date, Application.id)
    )
    return [_out(a) for a in apps]
