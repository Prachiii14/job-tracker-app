"""Pure business logic (no web framework, no database) so it is easy to test.

Covers column ordering for the kanban board, dashboard statistics and reminder states.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta

STATUSES = ["wishlist", "applied", "interview", "offer", "rejected"]

# Funnel stages in order. "rejected" and "wishlist" are not stages of progress.
_STAGE_RANK = {"applied": 1, "interview": 2, "offer": 3}


def reorder_column(ids: list[int], moving_id: int, index: int) -> list[int]:
    """Return `ids` with `moving_id` placed at `index` (clamped to a valid position).

    `moving_id` may or may not already be in the list (it is when reordering inside a
    column, and is not when a card arrives from another column).
    """
    remaining = [i for i in ids if i != moving_id]
    index = max(0, min(index, len(remaining)))
    remaining.insert(index, moving_id)
    return remaining


@dataclass
class AppRow:
    id: int
    status: str
    applied_date: date | None
    created_at: datetime


@dataclass
class EventRow:
    application_id: int
    to_status: str
    at: datetime


def _max_stage(app: AppRow, events: list[EventRow]) -> int:
    """Highest funnel stage an application ever reached (0 if it never left the wishlist)."""
    statuses = {app.status} | {e.to_status for e in events if e.application_id == app.id}
    return max((_STAGE_RANK.get(s, 0) for s in statuses), default=0)


def _week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())  # Monday


def compute_stats(apps: list[AppRow], events: list[EventRow], today: date, weeks: int = 8) -> dict:
    """Dashboard numbers.

    The funnel counts applications that *ever* reached a stage, so an application that
    got an interview and was later rejected still counts as an interview.
    """
    by_status = {s: 0 for s in STATUSES}
    for app in apps:
        if app.status in by_status:
            by_status[app.status] += 1

    funnel = {"applied": 0, "interview": 0, "offer": 0}
    sent_dates: list[date] = []
    for app in apps:
        rank = _max_stage(app, events)
        if rank >= 1:
            funnel["applied"] += 1
            sent_dates.append(app.applied_date or app.created_at.date())
        if rank >= 2:
            funnel["interview"] += 1
        if rank >= 3:
            funnel["offer"] += 1

    def rate(part: int) -> float | None:
        return round(part / funnel["applied"] * 100, 1) if funnel["applied"] else None

    this_week = _week_start(today)
    buckets = {this_week - timedelta(weeks=i): 0 for i in range(weeks - 1, -1, -1)}
    for d in sent_dates:
        key = _week_start(d)
        if key in buckets:
            buckets[key] += 1

    return {
        "total": len(apps),
        "active": by_status["applied"] + by_status["interview"],
        "by_status": by_status,
        "funnel": funnel,
        "interview_rate": rate(funnel["interview"]),
        "offer_rate": rate(funnel["offer"]),
        "weekly_applications": [{"week_start": k.isoformat(), "count": v} for k, v in buckets.items()],
    }


def reminder_state(due: date | None, today: date) -> str | None:
    """'overdue', 'today' or 'upcoming' for a reminder date (None if there is no reminder)."""
    if due is None:
        return None
    if due < today:
        return "overdue"
    if due == today:
        return "today"
    return "upcoming"
