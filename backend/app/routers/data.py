"""Calendar, .ics download and CSV import/export of the user's own applications."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..agenda import build_events, build_ics
from ..csvio import COLUMNS, export_csv, parse_import
from ..database import get_db
from ..deps import get_current_user
from ..events import record
from ..models import Application, ApplicationEvent, InterviewRound, User
from ..schemas import ApplicationCreate, ImportIn

router = APIRouter(tags=["data"])


def _events(db: Session, user: User) -> list[dict]:
    apps = list(db.scalars(select(Application).where(Application.user_id == user.id)))
    app_rows = [
        {"id": a.id, "company": a.company, "role": a.role, "status": a.status, "reminder_date": a.reminder_date, "reminder_note": a.reminder_note}
        for a in apps
    ]
    round_rows = [
        {"id": r.id, "application_id": a.id, "company": a.company, "role": a.role, "round_type": r.round_type, "scheduled_on": r.scheduled_on, "outcome": r.outcome}
        for a in apps
        for r in a.rounds
    ]
    return build_events(app_rows, round_rows)


@router.get("/calendar")
def calendar(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [{k: v for k, v in e.items() if k != "uid"} for e in _events(db, user)]


@router.get("/calendar.ics")
def calendar_ics(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return Response(
        build_ics(_events(db, user)),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="job-tracker.ics"'},
    )


@router.get("/export/applications.csv")
def export_applications(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    apps = db.scalars(select(Application).where(Application.user_id == user.id).order_by(Application.status, Application.position, Application.id))
    rows = [{c: getattr(a, c) for c in COLUMNS} for a in apps]
    return Response(
        export_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="applications.csv"'},
    )


@router.post("/import/applications")
def import_applications(data: ImportIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Add rows from a CSV. A row with the same company and role as an existing card is skipped, not duplicated."""
    try:
        rows, errors = parse_import(data.csv_text)
    except ValueError as exc:
        raise HTTPException(422, str(exc))

    existing = {(a.company.strip().lower(), a.role.strip().lower()) for a in db.scalars(select(Application).where(Application.user_id == user.id))}
    counts = dict(
        db.execute(
            select(Application.status, func.count()).where(Application.user_id == user.id).group_by(Application.status)
        ).all()
    )
    created = skipped = 0
    for row in rows:
        key = (row["company"].strip().lower(), row["role"].strip().lower())
        if key in existing:
            skipped += 1
            continue
        try:
            values = ApplicationCreate(**row).model_dump()
        except ValidationError as exc:
            errors.append({"line": 0, "message": f"{row['company']}: {exc.errors()[0]['msg']}"})
            continue
        if values["status"] == "applied" and not values.get("applied_date"):
            values["applied_date"] = date.today()
        position = counts.get(values["status"], 0)
        counts[values["status"]] = position + 1
        app = Application(user_id=user.id, position=position, **values)
        app.events.append(ApplicationEvent(from_status=None, to_status=values["status"]))
        db.add(app)
        record(db, user.id, "application_created")
        existing.add(key)
        created += 1
    db.commit()
    return {"created": created, "skipped": skipped, "errors": errors}