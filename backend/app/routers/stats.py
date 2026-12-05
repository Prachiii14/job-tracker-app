from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..logic import AppRow, EventRow, compute_stats
from ..models import Application, ApplicationEvent, User

router = APIRouter(tags=["stats"])


@router.get("/stats")
def stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    apps = list(db.scalars(select(Application).where(Application.user_id == user.id)))
    events = list(
        db.scalars(
            select(ApplicationEvent).join(Application).where(Application.user_id == user.id)
        )
    )
    return compute_stats(
        [AppRow(a.id, a.status, a.applied_date, a.created_at) for a in apps],
        [EventRow(e.application_id, e.to_status, e.at) for e in events],
        today=date.today(),
    )
