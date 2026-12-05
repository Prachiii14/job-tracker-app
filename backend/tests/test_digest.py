from datetime import date

from app.digest import build_digest

TODAY = date(2026, 12, 5)


def rem(day, company="Acme", note=None):
    return {"company": company, "role": "Dev", "reminder_date": day, "reminder_note": note}


def rnd(day, company="Acme"):
    return {"company": company, "role": "Dev", "round_type": "HR", "scheduled_on": day}


def test_nothing_due_returns_none():
    assert build_digest("Asha", [rem(date(2026, 12, 9))], [rnd(date(2026, 12, 20))], TODAY) is None
    assert build_digest("Asha", [], [], TODAY) is None


def test_today_and_tomorrow_are_included_and_worded():
    subject, body = build_digest("Asha", [rem(date(2026, 12, 6), "Deloitte", "Finish test"), rem(TODAY, "Acme")], [], TODAY)
    assert "2 things" in subject
    assert "today: Acme (Dev) - Follow up" in body
    assert "tomorrow: Deloitte (Dev) - Finish test" in body
    assert body.index("today") < body.index("tomorrow")


def test_overdue_reminders_are_not_repeated_daily():
    assert build_digest("Asha", [rem(date(2026, 12, 1))], [], TODAY) is None


def test_rounds_are_listed():
    subject, body = build_digest("Asha", [], [rnd(date(2026, 12, 6), "Infosys")], TODAY)
    assert "1 thing " in subject + " "
    assert "HR at Infosys" in body and "Interviews and tests" in body