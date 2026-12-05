"""Users send suggestions and bug reports; admins read them in the admin panel."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Feedback, User
from ..schemas import FeedbackIn

router = APIRouter(tags=["feedback"])

MAX_PER_DAY = 5


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
def send_feedback(body: FeedbackIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    since = datetime.now(timezone.utc) - timedelta(days=1)
    sent_today = db.scalar(
        select(func.count()).select_from(Feedback).where(Feedback.user_id == user.id, Feedback.created_at >= since)
    )
    if (sent_today or 0) >= MAX_PER_DAY:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You have sent a lot of feedback today. Please try again tomorrow.")
    db.add(Feedback(user_id=user.id, category=body.category, rating=body.rating, message=body.message))
    db.commit()
    return {"ok": True}