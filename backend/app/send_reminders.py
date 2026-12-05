"""Send each user an email about reminders and interviews due today or tomorrow.

Run it once a day (Windows Task Scheduler or cron):
    python -m app.send_reminders            # sends mail if SMTP_* is set in .env
    python -m app.send_reminders --dry-run  # only prints what would be sent
"""
import sys
from datetime import date
from email.message import EmailMessage

from sqlalchemy import select

from . import config
from .database import Base, SessionLocal, engine
from .digest import build_digest
from .mailer import send_message
from .models import Application, InterviewRound, User


def collect(db, user: User) -> tuple[list[dict], list[dict]]:
    apps = list(db.scalars(select(Application).where(Application.user_id == user.id)))
    reminders = [
        {"company": a.company, "role": a.role, "reminder_date": a.reminder_date, "reminder_note": a.reminder_note}
        for a in apps
        if a.reminder_date and a.status not in ("rejected", "offer")
    ]
    rounds = [
        {"company": a.company, "role": a.role, "round_type": r.round_type, "scheduled_on": r.scheduled_on}
        for a in apps
        for r in a.rounds
        if r.scheduled_on and r.outcome == "pending"
    ]
    return reminders, rounds


def main(argv: list[str]) -> int:
    dry_run = "--dry-run" in argv
    if not dry_run and not config.SMTP_HOST:
        print("SMTP_HOST is not set in .env, so nothing can be sent. Use --dry-run to preview.")
        return 1
    Base.metadata.create_all(bind=engine)
    today = date.today()
    sent = failed = 0
    with SessionLocal() as db:
        for user in db.scalars(select(User)):
            digest = build_digest(user.name, *collect(db, user), today)
            if digest is None:
                continue
            subject, body = digest
            if dry_run:
                print(f"--- to {user.email}\nSubject: {subject}\n{body}\n")
                sent += 1
                continue
            message = EmailMessage()
            message["Subject"], message["From"], message["To"] = subject, config.SMTP_FROM, user.email
            message.set_content(body)
            try:
                send_message(message)
                sent += 1
            except Exception as exc:  # one bad address must not stop everyone else's mail
                failed += 1
                print(f"Could not send to {user.email}: {exc}")
    print(f"{'Would send' if dry_run else 'Sent'}: {sent}, failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))