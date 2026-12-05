"""Usage tracking. Only the kind of action and the time are stored, never its content."""
from sqlalchemy.orm import Session

from .models import UsageEvent


def record(db: Session, user_id: int, kind: str) -> None:
    """Add a usage event to the current transaction (the caller commits)."""
    db.add(UsageEvent(user_id=user_id, kind=kind))
