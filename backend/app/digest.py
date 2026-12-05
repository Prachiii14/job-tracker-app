"""Builds the reminder email text. Pure logic: no database, no network, easy to test."""
from datetime import date, timedelta


def _when(day: date, today: date) -> str:
    if day == today:
        return "today"
    if day == today + timedelta(days=1):
        return "tomorrow"
    return day.isoformat()


def build_digest(name: str, reminders: list[dict], rounds: list[dict], today: date) -> tuple[str, str] | None:
    """Return (subject, body) for things due today or tomorrow, or None when there is nothing to say.

    reminders: [{company, role, reminder_date, reminder_note}]
    rounds:    [{company, role, round_type, scheduled_on}]
    """
    soon = {today, today + timedelta(days=1)}
    due = sorted((r for r in reminders if r["reminder_date"] in soon), key=lambda r: (r["reminder_date"], r["company"]))
    coming = sorted((r for r in rounds if r["scheduled_on"] in soon), key=lambda r: (r["scheduled_on"], r["company"]))
    if not due and not coming:
        return None

    lines = [f"Hi {name},", ""]
    if due:
        lines.append("Reminders:")
        for r in due:
            note = r.get("reminder_note") or "Follow up"
            lines.append(f"- {_when(r['reminder_date'], today)}: {r['company']} ({r['role']}) - {note}")
        lines.append("")
    if coming:
        lines.append("Interviews and tests:")
        for r in coming:
            lines.append(f"- {_when(r['scheduled_on'], today)}: {r['round_type']} at {r['company']} ({r['role']})")
        lines.append("")
    lines.append("Sent by your Job Tracker.")

    count = len(due) + len(coming)
    subject = f"Job Tracker: {count} thing{'s' if count != 1 else ''} due today or tomorrow"
    return subject, "\n".join(lines)