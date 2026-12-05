"""Pure usage-analytics logic for the admin panel (no web framework, no database).

All dates are UTC dates.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta

# Events that count as "the user was active". A signup alone does not.
ACTIVITY_KINDS = (
    "login",
    "application_created",
    "application_moved",
    "tips_used",
    "email_analyzed",
    "resume_tailored",
    "cover_letter",
)


@dataclass
class UserRow:
    id: int
    created_at: datetime


@dataclass
class UsageRow:
    user_id: int | None
    kind: str
    at: datetime


def _week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())  # Monday


def compute_overview(
    users: list[UserRow],
    events: list[UsageRow],
    feature_counts: dict[str, int],
    total_applications: int,
    today: date,
    weeks: int = 8,
    days: int = 14,
) -> dict:
    """Numbers for the admin dashboard: users, signups, active users and feature usage."""
    activity = [e for e in events if e.kind in ACTIVITY_KINDS and e.user_id is not None]

    def active_users(first: date, last: date) -> int:
        return len({e.user_id for e in activity if first <= e.at.date() <= last})

    def signed_up_since(first: date) -> int:
        return sum(1 for u in users if first <= u.created_at.date() <= today)

    this_week = _week_start(today)
    buckets = {this_week - timedelta(weeks=i): 0 for i in range(weeks - 1, -1, -1)}
    for u in users:
        key = _week_start(u.created_at.date())
        if key in buckets:
            buckets[key] += 1

    daily = []
    for i in range(days - 1, -1, -1):
        day = today - timedelta(days=i)
        daily.append(
            {
                "date": day.isoformat(),
                "active_users": active_users(day, day),
                "logins": sum(1 for e in events if e.kind == "login" and e.at.date() == day),
            }
        )

    return {
        "total_users": len(users),
        "new_users_7d": signed_up_since(today - timedelta(days=6)),
        "new_users_30d": signed_up_since(today - timedelta(days=29)),
        "active_today": active_users(today, today),
        "active_7d": active_users(today - timedelta(days=6), today),
        "active_30d": active_users(today - timedelta(days=29), today),
        "total_applications": total_applications,
        "signups_per_week": [{"week_start": k.isoformat(), "count": v} for k, v in buckets.items()],
        "daily_activity": daily,
        "feature_usage": {kind: feature_counts.get(kind, 0) for kind in ACTIVITY_KINDS},
    }