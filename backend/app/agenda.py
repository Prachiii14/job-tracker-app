"""Calendar entries (reminders and interview rounds) and the .ics file made from them. Pure logic."""
from datetime import date, datetime, timedelta, timezone


def build_events(apps: list[dict], rounds: list[dict]) -> list[dict]:
    """apps: {id, company, role, status, reminder_date, reminder_note}
    rounds: {id, application_id, company, role, round_type, scheduled_on, outcome}
    Returns entries sorted by date. Reminders of rejected applications are left out."""
    events = []
    for a in apps:
        if a.get("reminder_date") and a["status"] != "rejected":
            note = a.get("reminder_note") or "Follow up"
            events.append(
                {
                    "date": a["reminder_date"].isoformat(),
                    "kind": "reminder",
                    "title": f"{note}: {a['company']}",
                    "detail": a["role"],
                    "application_id": a["id"],
                    "uid": f"reminder-{a['id']}",
                }
            )
    for r in rounds:
        if r.get("scheduled_on"):
            events.append(
                {
                    "date": r["scheduled_on"].isoformat(),
                    "kind": "round",
                    "title": f"{r['round_type']}: {r['company']}",
                    "detail": r["role"],
                    "application_id": r["application_id"],
                    "uid": f"round-{r['id']}",
                }
            )
    return sorted(events, key=lambda e: (e["date"], e["kind"], e["title"]))


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")


def _fold(line: str) -> str:
    """Lines in an .ics file are at most 75 bytes; longer ones continue on the next line after a space."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts, current, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        limit = 75 if not parts else 74  # continuation lines start with a space
        if size + n > limit:
            parts.append(current)
            current, size = "", 0
        current += ch
        size += n
    parts.append(current)
    return "\r\n ".join(parts)


def build_ics(events: list[dict], now: datetime | None = None) -> str:
    """All-day events, so no time zone problems. Line endings are CRLF as the format requires."""
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Job Tracker//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    for e in events:
        day = date.fromisoformat(e["date"])
        lines += [
            "BEGIN:VEVENT",
            f"UID:{e['uid']}@jobtracker.local",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{(day + timedelta(days=1)).strftime('%Y%m%d')}",
            f"SUMMARY:{_escape(e['title'])}",
        ]
        if e.get("detail"):
            lines.append(f"DESCRIPTION:{_escape(e['detail'])}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"