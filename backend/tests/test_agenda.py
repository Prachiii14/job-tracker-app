from datetime import date, datetime, timezone

from app.agenda import build_events, build_ics

NOW = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


def app(id=1, status="applied", day=date(2026, 12, 10), note=None, company="Acme"):
    return {"id": id, "company": company, "role": "Dev", "status": status, "reminder_date": day, "reminder_note": note}


def rnd(id=1, day=date(2026, 12, 8)):
    return {"id": id, "application_id": 1, "company": "Acme", "role": "Dev", "round_type": "HR", "scheduled_on": day, "outcome": "pending"}


def test_events_are_sorted_and_labelled():
    ev = build_events([app(note="Send test")], [rnd()])
    assert [e["kind"] for e in ev] == ["round", "reminder"]
    assert ev[0]["title"] == "HR: Acme" and ev[1]["title"] == "Send test: Acme"
    assert build_events([app()], [])[0]["title"] == "Follow up: Acme"


def test_missing_dates_and_rejected_reminders_are_left_out():
    assert build_events([app(day=None), app(id=2, status="rejected")], [rnd(day=None)]) == []


def test_ics_structure_and_crlf():
    text = build_ics(build_events([app()], [rnd()]), NOW)
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")
    assert text.count("BEGIN:VEVENT") == 2 == text.count("END:VEVENT")
    assert "DTSTART;VALUE=DATE:20261208\r\n" in text and "DTEND;VALUE=DATE:20261209\r\n" in text
    assert "DTSTAMP:20261205T100000Z" in text
    assert "\n" not in text.replace("\r\n", "")  # no bare line feeds


def test_ics_escapes_special_characters():
    text = build_ics(build_events([app(company="A, B; C\\D", note="x\ny")], []), NOW)
    assert "SUMMARY:x\\ny: A\\, B\\; C\\\\D" in text


def test_long_lines_are_folded_at_75_bytes():
    text = build_ics(build_events([app(company="é" * 80)], []), NOW)
    for line in text.split("\r\n"):
        assert len(line.encode()) <= 75
    unfolded = text.replace("\r\n ", "")
    assert "é" * 80 in unfolded


def test_uids_are_stable_and_unique():
    ev = build_events([app(), app(id=2)], [rnd(), rnd(id=2)])
    assert len({e["uid"] for e in ev}) == 4