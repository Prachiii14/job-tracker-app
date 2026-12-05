"""End-to-end API tests against an in-memory SQLite database.

They are skipped automatically when FastAPI, SQLAlchemy or httpx are not installed.
"""
from datetime import date, timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.ai import NotConfigured  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.routers.ai import get_tips_generator  # noqa: E402


class FakeTips:
    def __init__(self):
        self.seen = None

    def tips(self, job_description, resume):
        self.seen = (job_description, resume)
        return "- add Docker\n- mention FastAPI"


class UnconfiguredTips:
    def tips(self, job_description, resume):
        raise NotConfigured("GEMINI_API_KEY is not set on the server.")


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def signup(client, email="a@example.com", password="password123", name="Asha"):
    r = client.post("/auth/register", json={"name": name, "email": email, "password": password})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def add(client, headers, company="Acme", role="Dev", **extra):
    r = client.post("/applications", json={"company": company, "role": role, **extra}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def board(client, headers):
    rows = client.get("/applications", headers=headers).json()
    columns = {}
    for row in rows:
        columns.setdefault(row["status"], []).append(row["company"])
    return columns


# ---------- auth ----------

def test_register_login_me(client):
    headers = signup(client)
    assert client.get("/auth/me", headers=headers).json()["email"] == "a@example.com"
    r = client.post("/auth/login", json={"email": "A@Example.com", "password": "password123"})
    assert r.status_code == 200 and r.json()["user"]["name"] == "Asha"


def test_duplicate_email_and_bad_credentials(client):
    signup(client)
    dup = client.post("/auth/register", json={"name": "X", "email": "a@example.com", "password": "password123"})
    assert dup.status_code == 409
    assert client.post("/auth/login", json={"email": "a@example.com", "password": "nope"}).status_code == 401
    assert client.post("/auth/login", json={"email": "who@example.com", "password": "nope"}).status_code == 401


def test_register_validation(client):
    bad = {"name": "X", "email": "not-an-email", "password": "password123"}
    assert client.post("/auth/register", json=bad).status_code == 422
    short = {"name": "X", "email": "b@example.com", "password": "short"}
    assert client.post("/auth/register", json=short).status_code == 422


def test_endpoints_require_login(client):
    assert client.get("/applications").status_code == 401
    assert client.get("/stats").status_code == 401
    bad = {"Authorization": "Bearer garbage"}
    assert client.get("/applications", headers=bad).status_code == 401


# ---------- applications ----------

def test_create_and_validation(client):
    h = signup(client)
    a = add(client, h, "Deloitte", "Analyst", status="applied", job_url="https://example.com/job")
    assert a["status"] == "applied" and a["applied_date"] == date.today().isoformat()
    for bad in [
        {"company": "X", "role": "Y", "status": "hired"},
        {"company": "X", "role": "Y", "job_url": "javascript:alert(1)"},
        {"company": "", "role": "Y"},
    ]:
        assert client.post("/applications", json=bad, headers=h).status_code == 422


def test_users_cannot_see_or_change_each_others_data(client):
    h1, h2 = signup(client, "a@example.com"), signup(client, "b@example.com")
    app_id = add(client, h1)["id"]
    assert client.get("/applications", headers=h2).json() == []
    assert client.get(f"/applications/{app_id}", headers=h2).status_code == 404
    assert client.patch(f"/applications/{app_id}", json={"notes": "x"}, headers=h2).status_code == 404
    assert client.delete(f"/applications/{app_id}", headers=h2).status_code == 404
    move = client.post(f"/applications/{app_id}/move", json={"status": "offer", "position": 0}, headers=h2)
    assert move.status_code == 404


def test_update_and_required_fields_cannot_be_cleared(client):
    h = signup(client)
    app_id = add(client, h)["id"]
    r = client.patch(f"/applications/{app_id}", json={"notes": "called HR", "company": "NewCo"}, headers=h)
    assert r.json()["notes"] == "called HR" and r.json()["company"] == "NewCo"
    assert client.patch(f"/applications/{app_id}", json={"company": None}, headers=h).status_code == 422


def test_move_within_and_across_columns(client):
    h = signup(client)
    ids = {n: add(client, h, n)["id"] for n in ["A", "B", "C"]}
    assert board(client, h)["wishlist"] == ["A", "B", "C"]

    client.post(f"/applications/{ids['C']}/move", json={"status": "wishlist", "position": 0}, headers=h)
    assert board(client, h)["wishlist"] == ["C", "A", "B"]

    r = client.post(f"/applications/{ids['A']}/move", json={"status": "applied", "position": 0}, headers=h)
    assert r.json()["applied_date"] == date.today().isoformat()
    cols = board(client, h)
    assert cols["wishlist"] == ["C", "B"] and cols["applied"] == ["A"]

    rows = {x["company"]: x["position"] for x in client.get("/applications", headers=h).json()}
    assert rows == {"C": 0, "B": 1, "A": 0}  # positions are renumbered with no gaps

    events = client.get(f"/applications/{ids['A']}", headers=h).json()["events"]
    assert [(e["from_status"], e["to_status"]) for e in events] == [(None, "wishlist"), ("wishlist", "applied")]


def test_delete_closes_the_gap(client):
    h = signup(client)
    ids = [add(client, h, n)["id"] for n in ["A", "B", "C"]]
    assert client.delete(f"/applications/{ids[0]}", headers=h).status_code == 204
    rows = {x["company"]: x["position"] for x in client.get("/applications", headers=h).json()}
    assert rows == {"B": 0, "C": 1}


# ---------- stats and reminders ----------

def test_stats_reflect_moves(client):
    h = signup(client)
    a, b = add(client, h, "A")["id"], add(client, h, "B")["id"]
    client.post(f"/applications/{a}/move", json={"status": "applied", "position": 0}, headers=h)
    client.post(f"/applications/{a}/move", json={"status": "interview", "position": 0}, headers=h)
    client.post(f"/applications/{a}/move", json={"status": "rejected", "position": 0}, headers=h)
    client.post(f"/applications/{b}/move", json={"status": "applied", "position": 0}, headers=h)
    s = client.get("/stats", headers=h).json()
    assert s["total"] == 2
    assert s["funnel"] == {"applied": 2, "interview": 1, "offer": 0}
    assert s["interview_rate"] == 50.0
    assert s["weekly_applications"][-1]["count"] == 2


def test_reminders(client):
    h = signup(client)
    today = date.today()
    add(client, h, "Late", reminder_date=(today - timedelta(days=2)).isoformat())
    add(client, h, "Soon", reminder_date=(today + timedelta(days=3)).isoformat())
    add(client, h, "Far", reminder_date=(today + timedelta(days=60)).isoformat())
    add(client, h, "NoReminder")
    r = client.get("/reminders", headers=h).json()
    assert [(x["company"], x["reminder_state"]) for x in r] == [("Late", "overdue"), ("Soon", "upcoming")]


# ---------- AI tips ----------

def test_resume_tips_uses_the_job_description(client):
    h = signup(client)
    fake = FakeTips()
    app.dependency_overrides[get_tips_generator] = lambda: fake
    app_id = add(client, h, job_description="We need Python, FastAPI and Docker experience.")["id"]
    r = client.post("/ai/resume-tips", json={"application_id": app_id, "resume_text": "x" * 80}, headers=h)
    assert r.status_code == 200 and "Docker" in r.json()["tips"]
    assert fake.seen[0].startswith("We need Python")


def test_resume_tips_errors(client):
    h = signup(client)
    app.dependency_overrides[get_tips_generator] = lambda: FakeTips()
    no_jd = add(client, h)["id"]
    body = {"application_id": no_jd, "resume_text": "x" * 80}
    assert client.post("/ai/resume-tips", json=body, headers=h).status_code == 422
    assert client.post("/ai/resume-tips", json={**body, "application_id": 9999}, headers=h).status_code == 404

    app.dependency_overrides[get_tips_generator] = lambda: UnconfiguredTips()
    with_jd = add(client, h, job_description="Python role")["id"]
    r = client.post("/ai/resume-tips", json={**body, "application_id": with_jd}, headers=h)
    assert r.status_code == 503


# ---------- admin usage panel ----------

def test_admin_endpoints_are_admin_only(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "ADMIN_EMAILS", {"admin@example.com"})
    user = signup(client, "user@example.com")
    assert client.get("/admin/overview", headers=user).status_code == 403
    assert client.get("/admin/users", headers=user).status_code == 403
    assert client.get("/admin/overview").status_code == 401
    assert client.get("/auth/me", headers=user).json()["is_admin"] is False

    admin = signup(client, "ADMIN@example.com")  # emails are matched case-insensitively
    assert client.get("/auth/me", headers=admin).json()["is_admin"] is True
    assert client.get("/admin/overview", headers=admin).status_code == 200


def test_admin_sees_usage_numbers_but_never_private_content(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "ADMIN_EMAILS", {"admin@example.com"})
    admin = signup(client, "admin@example.com", name="Boss")
    user = signup(client, "user@example.com", name="Asha")
    client.post("/auth/login", json={"email": "user@example.com", "password": "password123"})
    app_id = add(client, user, "Acme", "Dev", notes="secret-note-123", job_description="secret-jd-456")["id"]
    client.post(f"/applications/{app_id}/move", json={"status": "applied", "position": 0}, headers=user)

    overview_resp = client.get("/admin/overview", headers=admin)
    o = overview_resp.json()
    assert o["total_users"] == 2
    assert o["total_applications"] == 1
    assert o["new_users_7d"] == 2
    assert o["active_today"] == 1  # only the user did anything beyond signing up
    assert o["feature_usage"]["application_created"] == 1
    assert o["feature_usage"]["application_moved"] == 1
    assert o["feature_usage"]["login"] == 1

    users_resp = client.get("/admin/users", headers=admin)
    rows = {u["email"]: u for u in users_resp.json()}
    assert rows["user@example.com"]["applications"] == 1
    assert rows["user@example.com"]["logins"] == 1
    assert rows["user@example.com"]["last_active"] is not None
    assert rows["admin@example.com"]["is_admin"] is True
    assert rows["admin@example.com"]["last_active"] is None

    for text in (overview_resp.text, users_resp.text):
        assert "secret-note-123" not in text and "secret-jd-456" not in text
        assert "password" not in text.lower()


def test_ai_tips_are_counted(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "ADMIN_EMAILS", {"admin@example.com"})
    admin = signup(client, "admin@example.com")
    user = signup(client, "user@example.com")
    app.dependency_overrides[get_tips_generator] = lambda: FakeTips()
    app_id = add(client, user, job_description="Python role")["id"]
    client.post("/ai/resume-tips", json={"application_id": app_id, "resume_text": "x" * 80}, headers=user)
    assert client.get("/admin/overview", headers=admin).json()["feature_usage"]["tips_used"] == 1


# ---------- email analyzer and resume tailoring ----------

from app.domaincheck import DomainInfo  # noqa: E402
from app.routers.ai import get_domain_checker, get_email_analyzer, get_tailor  # noqa: E402

SCAM_EMAIL = (
    "From: HR Team <hr.deloitte.careers@gmail.com>\n"
    "Subject: Selected!\n\n"
    "Congratulations, you are selected. Pay a registration fee of Rs 2,500 and message us on WhatsApp today."
)
ASSESSMENT_REPLY = (
    '{"type": "assessment", "company": "Deloitte", "role": "Analyst", "deadline": "2026-12-10",'
    ' "deadline_note": "Finish the online test", "summary": "Assessment invite."}'
)


class FakeAnalyzer:
    def __init__(self, reply=ASSESSMENT_REPLY):
        self.reply = reply

    def analyze(self, email_text, today):
        return self.reply


class BrokenAnalyzer:
    def analyze(self, email_text, today):
        raise RuntimeError("boom")


class UnconfiguredAnalyzer:
    def analyze(self, email_text, today):
        raise NotConfigured("GEMINI_API_KEY is not set on the server.")


class FakeTailor:
    def __init__(self, reply):
        self.reply = reply

    def tailor(self, job_description, resume):
        return self.reply


RESUME_TEXT = "Built backend functionality for eLegalMetrology using Python and Django. Integrated voice-to-text."


def use(analyzer=None, checker=None, tailor=None):
    if analyzer is not None:
        app.dependency_overrides[get_email_analyzer] = lambda: analyzer
    app.dependency_overrides[get_domain_checker] = lambda: (checker or (lambda d: DomainInfo()))
    if tailor is not None:
        app.dependency_overrides[get_tailor] = lambda: tailor


def test_analyze_email_returns_facts_and_scam_risk(client):
    h = signup(client)
    use(FakeAnalyzer(), checker=lambda d: DomainInfo(age_days=12, resolves=True))
    r = client.post("/ai/analyze-email", json={"email_text": SCAM_EMAIL}, headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["type"] == "assessment" and body["company"] == "Deloitte" and body["deadline"] == "2026-12-10"
    assert body["sender"] == "hr.deloitte.careers@gmail.com" and body["sender_domain"] == "gmail.com"
    assert body["scam"]["level"] == "likely_scam"
    assert {x["code"] for x in body["scam"]["reasons"]} >= {"free_mail", "payment", "messaging"}


def test_analyze_email_uses_the_sender_field_when_given(client):
    h = signup(client)
    seen = []
    use(FakeAnalyzer(), checker=lambda d: seen.append(d) or DomainInfo())
    text = "Your Deloitte assessment link is ready. Please finish it this week."
    r = client.post("/ai/analyze-email", json={"email_text": text, "sender": "x@hackerrank.com"}, headers=h)
    assert r.json()["scam"]["level"] == "looks_ok" and seen == ["hackerrank.com"]


def test_analyze_email_errors(client):
    h = signup(client)
    text = "x" * 60
    assert client.post("/ai/analyze-email", json={"email_text": text}).status_code == 401
    assert client.post("/ai/analyze-email", json={"email_text": "short"}, headers=h).status_code == 422
    use(UnconfiguredAnalyzer())
    assert client.post("/ai/analyze-email", json={"email_text": text}, headers=h).status_code == 503
    use(BrokenAnalyzer())
    assert client.post("/ai/analyze-email", json={"email_text": text}, headers=h).status_code == 502
    use(FakeAnalyzer("this is not json"))
    assert client.post("/ai/analyze-email", json={"email_text": text}, headers=h).status_code == 502


def test_tailor_resume_filters_invented_lines_and_saves(client):
    h = signup(client)
    reply = (
        '{"summary": "Python and Django developer.", "changes": ['
        '{"original": "Built backend functionality for eLegalMetrology using Python and Django.",'
        ' "suggested": "Developed Django backend features for eLegalMetrology.", "reason": "fits"},'
        '{"original": "Managed a team of 20 engineers at Google.", "suggested": "Led teams.", "reason": "x"}],'
        ' "missing_keywords": ["Docker"], "emphasize": []}'
    )
    use(tailor=FakeTailor(reply))
    app_id = add(client, h, job_description="Django developer with Docker")["id"]
    r = client.post("/ai/tailor-resume", json={"application_id": app_id, "resume_text": RESUME_TEXT}, headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["changes"]) == 1 and body["dropped"] == 1 and body["missing_keywords"] == ["Docker"]

    saved = client.get(f"/ai/tailored/{app_id}", headers=h)
    assert saved.status_code == 200 and saved.json() == body

    client.post("/ai/tailor-resume", json={"application_id": app_id, "resume_text": RESUME_TEXT}, headers=h)
    assert client.get(f"/ai/tailored/{app_id}", headers=h).status_code == 200  # replaced, not duplicated


def test_tailor_resume_rules(client):
    h1, h2 = signup(client, "a@example.com"), signup(client, "b@example.com")
    use(tailor=FakeTailor('{"summary": "", "changes": []}'))
    no_jd = add(client, h1)["id"]
    with_jd = add(client, h1, job_description="Django developer")["id"]
    body = {"resume_text": RESUME_TEXT}
    assert client.post("/ai/tailor-resume", json={**body, "application_id": no_jd}, headers=h1).status_code == 422
    assert client.post("/ai/tailor-resume", json={**body, "application_id": with_jd}, headers=h2).status_code == 404
    assert client.get(f"/ai/tailored/{with_jd}", headers=h1).status_code == 404  # nothing saved yet
    client.post("/ai/tailor-resume", json={**body, "application_id": with_jd}, headers=h1)
    assert client.get(f"/ai/tailored/{with_jd}", headers=h2).status_code == 404  # private to the owner


def test_new_features_are_counted_for_the_admin(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "ADMIN_EMAILS", {"admin@example.com"})
    admin = signup(client, "admin@example.com")
    user = signup(client, "user@example.com")
    use(FakeAnalyzer(), tailor=FakeTailor('{"summary": "", "changes": []}'))
    client.post("/ai/analyze-email", json={"email_text": SCAM_EMAIL}, headers=user)
    app_id = add(client, user, job_description="Django developer")["id"]
    client.post("/ai/tailor-resume", json={"application_id": app_id, "resume_text": RESUME_TEXT}, headers=user)
    usage = client.get("/admin/overview", headers=admin).json()["feature_usage"]
    assert usage["email_analyzed"] == 1 and usage["resume_tailored"] == 1


# ---------- interview rounds, contacts, resume versions ----------

LONG_RESUME = "Python and Django developer. Built the eLegalMetrology backend. BCA graduate. " * 2


def test_rounds_crud_and_clearing(client):
    h = signup(client)
    app_id = add(client, h)["id"]
    r = client.post(f"/applications/{app_id}/rounds", json={"round_type": "  HR  ", "scheduled_on": "2026-12-10", "questions": "  Why us?  "}, headers=h)
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    assert r.json()["round_type"] == "HR" and r.json()["outcome"] == "pending" and r.json()["questions"] == "Why us?"

    r = client.patch(f"/applications/{app_id}/rounds/{rid}", json={"outcome": "passed", "learnings": "Be concise", "scheduled_on": None}, headers=h)
    assert r.status_code == 200 and r.json()["outcome"] == "passed" and r.json()["scheduled_on"] is None
    assert r.json()["questions"] == "Why us?"  # untouched fields stay

    r = client.patch(f"/applications/{app_id}/rounds/{rid}", json={"questions": "   "}, headers=h)
    assert r.json()["questions"] is None

    assert len(client.get(f"/applications/{app_id}/rounds", headers=h).json()) == 1
    assert client.delete(f"/applications/{app_id}/rounds/{rid}", headers=h).status_code == 204
    assert client.get(f"/applications/{app_id}/rounds", headers=h).json() == []


def test_round_validation_and_limit(client):
    h = signup(client)
    app_id = add(client, h)["id"]
    url = f"/applications/{app_id}/rounds"
    assert client.post(url, json={"round_type": "   "}, headers=h).status_code == 422
    assert client.post(url, json={"round_type": "HR", "outcome": "maybe"}, headers=h).status_code == 422
    rid = client.post(url, json={"round_type": "HR"}, headers=h).json()["id"]
    assert client.patch(f"{url}/{rid}", json={"round_type": " "}, headers=h).status_code == 422
    for _ in range(29):
        assert client.post(url, json={"round_type": "Test"}, headers=h).status_code == 201
    assert client.post(url, json={"round_type": "Extra"}, headers=h).status_code == 422


def test_contacts_crud_and_validation(client):
    h = signup(client)
    app_id = add(client, h)["id"]
    url = f"/applications/{app_id}/contacts"
    ok = {"name": "Riya", "title": "Recruiter", "email": "riya@acme.com", "linkedin_url": "https://linkedin.com/in/riya"}
    r = client.post(url, json=ok, headers=h)
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    assert client.post(url, json={**ok, "email": "nope"}, headers=h).status_code == 422
    assert client.post(url, json={**ok, "linkedin_url": "javascript:alert(1)"}, headers=h).status_code == 422
    assert client.post(url, json={"name": "  "}, headers=h).status_code == 422

    r = client.patch(f"{url}/{cid}", json={"phone": "+91 99999 99999", "email": None}, headers=h)
    assert r.status_code == 200 and r.json()["phone"] == "+91 99999 99999" and r.json()["email"] is None
    assert r.json()["name"] == "Riya"
    assert client.patch(f"{url}/{cid}", json={"linkedin_url": "ftp://x"}, headers=h).status_code == 422
    assert client.delete(f"{url}/{cid}", headers=h).status_code == 204
    assert client.get(url, headers=h).json() == []


def test_rounds_and_contacts_are_private_and_deleted_with_the_application(client):
    h1, h2 = signup(client, "a@example.com"), signup(client, "b@example.com")
    app_id = add(client, h1)["id"]
    rid = client.post(f"/applications/{app_id}/rounds", json={"round_type": "HR"}, headers=h1).json()["id"]
    cid = client.post(f"/applications/{app_id}/contacts", json={"name": "Riya"}, headers=h1).json()["id"]
    other = add(client, h1, company="Other")["id"]

    for method, path, body in [
        ("get", f"/applications/{app_id}/rounds", None),
        ("post", f"/applications/{app_id}/rounds", {"round_type": "HR"}),
        ("patch", f"/applications/{app_id}/rounds/{rid}", {"outcome": "failed"}),
        ("delete", f"/applications/{app_id}/rounds/{rid}", None),
        ("get", f"/applications/{app_id}/contacts", None),
        ("post", f"/applications/{app_id}/contacts", {"name": "X"}),
        ("patch", f"/applications/{app_id}/contacts/{cid}", {"name": "X"}),
        ("delete", f"/applications/{app_id}/contacts/{cid}", None),
    ]:
        r = getattr(client, method)(path, headers=h2, **({"json": body} if body else {}))
        assert r.status_code == 404, (method, path, r.status_code)
    # an id from a different application of the same owner does not work either
    assert client.patch(f"/applications/{other}/rounds/{rid}", json={"outcome": "failed"}, headers=h1).status_code == 404
    assert client.get("/applications/%d/rounds" % app_id).status_code == 401

    client.delete(f"/applications/{app_id}", headers=h1)
    assert client.get(f"/applications/{app_id}/rounds", headers=h1).status_code == 404


def test_resume_versions_crud_limit_and_privacy(client):
    h1, h2 = signup(client, "a@example.com"), signup(client, "b@example.com")
    r = client.post("/resumes", json={"name": " Analyst ", "content": LONG_RESUME}, headers=h1)
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    assert r.json()["name"] == "Analyst"
    assert client.post("/resumes", json={"name": "x", "content": "too short"}, headers=h1).status_code == 422
    assert client.post("/resumes", json={"name": "  ", "content": LONG_RESUME}, headers=h1).status_code == 422

    r = client.patch(f"/resumes/{rid}", json={"name": "Developer"}, headers=h1)
    assert r.status_code == 200 and r.json()["name"] == "Developer" and r.json()["content"] == LONG_RESUME
    assert [x["name"] for x in client.get("/resumes", headers=h1).json()] == ["Developer"]

    assert client.get("/resumes", headers=h2).json() == []
    assert client.patch(f"/resumes/{rid}", json={"name": "Hacked"}, headers=h2).status_code == 404
    assert client.delete(f"/resumes/{rid}", headers=h2).status_code == 404
    assert client.get("/resumes").status_code == 401

    for i in range(9):
        assert client.post("/resumes", json={"name": f"v{i}", "content": LONG_RESUME}, headers=h1).status_code == 201
    assert client.post("/resumes", json={"name": "extra", "content": LONG_RESUME}, headers=h1).status_code == 422
    assert client.delete(f"/resumes/{rid}", headers=h1).status_code == 204


# ---------- cover letter, calendar, CSV, password reset ----------

from app.coverletter import CoverLetterWriter  # noqa: E402,F401
from app.routers.ai import get_cover_letter_writer  # noqa: E402
from app.routers.auth import get_mailer  # noqa: E402

LETTER = (
    "Dear Hiring Manager,\n\nI am excited to apply for the Dev role at Acme. I built the eLegalMetrology backend "
    "with Python and Django. I led 40 engineers.\n\nI would welcome the chance to talk.\n\nSincerely,\n[Your name]"
)


class FakeWriter:
    def __init__(self, reply=LETTER):
        self.reply = reply

    def write(self, company, role, job_description, resume):
        return self.reply


def test_cover_letter_removes_invented_numbers_and_is_counted(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "ADMIN_EMAILS", {"admin@example.com"})
    admin = signup(client, "admin@example.com")
    h = signup(client, "user@example.com")
    app.dependency_overrides[get_cover_letter_writer] = lambda: FakeWriter()
    app_id = add(client, h, job_description="Django developer")["id"]
    r = client.post("/ai/cover-letter", json={"application_id": app_id, "resume_text": RESUME_TEXT}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["dropped"] == 1 and "40" not in r.json()["letter"]
    assert client.get("/admin/overview", headers=admin).json()["feature_usage"]["cover_letter"] == 1


def test_cover_letter_errors(client):
    h1, h2 = signup(client, "a@example.com"), signup(client, "b@example.com")
    app.dependency_overrides[get_cover_letter_writer] = lambda: FakeWriter()
    no_jd = add(client, h1)["id"]
    with_jd = add(client, h1, job_description="Django developer")["id"]
    body = {"resume_text": RESUME_TEXT}
    assert client.post("/ai/cover-letter", json={**body, "application_id": no_jd}, headers=h1).status_code == 422
    assert client.post("/ai/cover-letter", json={**body, "application_id": with_jd}, headers=h2).status_code == 404
    assert client.post("/ai/cover-letter", json={**body, "application_id": with_jd}).status_code == 401
    app.dependency_overrides[get_cover_letter_writer] = lambda: FakeWriter("too short")
    assert client.post("/ai/cover-letter", json={**body, "application_id": with_jd}, headers=h1).status_code == 502


def test_calendar_json_and_ics(client):
    h1, h2 = signup(client, "a@example.com"), signup(client, "b@example.com")
    app_id = add(client, h1, reminder_date="2026-12-10", reminder_note="Send test")["id"]
    add(client, h1, company="Done", status="rejected", reminder_date="2026-12-11")
    client.post(f"/applications/{app_id}/rounds", json={"round_type": "HR", "scheduled_on": "2026-12-12"}, headers=h1)
    events = client.get("/calendar", headers=h1).json()
    assert [e["kind"] for e in events] == ["reminder", "round"] and events[0]["title"] == "Send test: Acme"
    assert client.get("/calendar", headers=h2).json() == []
    ics = client.get("/calendar.ics", headers=h1)
    assert ics.status_code == 200 and ics.headers["content-type"].startswith("text/calendar")
    assert "BEGIN:VEVENT" in ics.text and "Send test: Acme" in ics.text and "Done" not in ics.text
    assert client.get("/calendar.ics").status_code == 401


def test_csv_export_import_round_trip_and_privacy(client):
    h1, h2 = signup(client, "a@example.com"), signup(client, "b@example.com")
    add(client, h1, company="Acme", role="Dev", salary="6 LPA", notes="=cmd()")
    out = client.get("/export/applications.csv", headers=h1)
    assert out.status_code == 200 and out.headers["content-type"].startswith("text/csv")
    assert "Acme" in out.text and "'=cmd()" in out.text
    assert "Acme" not in client.get("/export/applications.csv", headers=h2).text

    r = client.post("/import/applications", json={"csv_text": out.text}, headers=h2)
    assert r.status_code == 200 and r.json()["created"] == 1 and r.json()["errors"] == []
    again = client.post("/import/applications", json={"csv_text": out.text}, headers=h2).json()
    assert again["created"] == 0 and again["skipped"] == 1  # no duplicates
    assert board(client, h2) == {"wishlist": ["Acme"]}
    assert client.get("/applications", headers=h2).json()[0]["notes"] == "=cmd()"


def test_csv_import_reports_bad_rows_and_bad_files(client):
    h = signup(client)
    text = "company,role,status\nAcme,Dev,applied\n,Dev,\nZed,Dev,flying\nNew,Dev,offer\n"
    r = client.post("/import/applications", json={"csv_text": text}, headers=h)
    assert r.status_code == 200 and r.json()["created"] == 2
    assert [e["line"] for e in r.json()["errors"]] == [3, 4]
    assert board(client, h) == {"applied": ["Acme"], "offer": ["New"]}
    assert client.post("/import/applications", json={"csv_text": "name,x\na,b"}, headers=h).status_code == 422
    assert client.post("/import/applications", json={"csv_text": text}).status_code == 401


class Outbox:
    def __init__(self):
        self.sent = []

    def __call__(self, to, subject, body):
        self.sent.append((to, subject, body))


def token_from(outbox):
    body = outbox.sent[-1][2]
    return body.split("?reset=")[1].split()[0]


def test_password_reset_flow(client):
    signup(client, "a@example.com", password="oldpassword1")
    box = Outbox()
    app.dependency_overrides[get_mailer] = lambda: box
    r = client.post("/auth/forgot-password", json={"email": "A@example.com"})
    assert r.status_code == 200 and len(box.sent) == 1 and box.sent[0][0] == "a@example.com"
    token = token_from(box)

    assert client.post("/auth/reset-password", json={"token": token, "password": "short"}).status_code == 422
    assert client.post("/auth/reset-password", json={"token": "x" * 20, "password": "newpassword1"}).status_code == 400
    assert client.post("/auth/reset-password", json={"token": token, "password": "newpassword1"}).status_code == 200
    # the link works once
    assert client.post("/auth/reset-password", json={"token": token, "password": "another-pass1"}).status_code == 400
    assert client.post("/auth/login", json={"email": "a@example.com", "password": "oldpassword1"}).status_code == 401
    assert client.post("/auth/login", json={"email": "a@example.com", "password": "newpassword1"}).status_code == 200


def test_forgot_password_does_not_reveal_which_emails_exist(client):
    signup(client, "a@example.com")
    box = Outbox()
    app.dependency_overrides[get_mailer] = lambda: box
    known = client.post("/auth/forgot-password", json={"email": "a@example.com"})
    unknown = client.post("/auth/forgot-password", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200 and known.json() == unknown.json()
    assert len(box.sent) == 1


def test_reset_links_are_limited_and_a_failing_mailer_does_not_break_the_reply(client):
    signup(client, "a@example.com")
    box = Outbox()
    app.dependency_overrides[get_mailer] = lambda: box
    for _ in range(8):
        assert client.post("/auth/forgot-password", json={"email": "a@example.com"}).status_code == 200
    assert len(box.sent) == 5

    def broken(to, subject, body):
        raise RuntimeError("smtp down")

    app.dependency_overrides[get_mailer] = lambda: broken
    signup(client, "b@example.com")
    assert client.post("/auth/forgot-password", json={"email": "b@example.com"}).status_code == 200


def test_reset_link_expires(client, monkeypatch):
    from app import config

    signup(client, "a@example.com")
    box = Outbox()
    app.dependency_overrides[get_mailer] = lambda: box
    monkeypatch.setattr(config, "RESET_MINUTES", -1)  # already expired when created
    client.post("/auth/forgot-password", json={"email": "a@example.com"})
    r = client.post("/auth/reset-password", json={"token": token_from(box), "password": "newpassword1"})
    assert r.status_code == 400


# ---------- feedback ----------

def test_feedback_is_sent_by_users_and_read_by_admins(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "ADMIN_EMAILS", {"admin@example.com"})
    user = signup(client, "user@example.com", name="Riya")
    admin = signup(client, "admin@example.com", name="Boss")

    assert client.post("/feedback", json={"message": "Add a dark mode"}).status_code == 401
    assert client.post("/feedback", json={"message": "hi"}, headers=user).status_code == 422
    assert client.post("/feedback", json={"message": "Add salary tracking", "category": "nope"}, headers=user).status_code == 422
    assert client.post("/feedback", json={"message": "Add salary tracking", "rating": 9}, headers=user).status_code == 422
    r = client.post("/feedback", json={"message": "Add salary tracking", "category": "idea", "rating": 5}, headers=user)
    assert r.status_code == 201

    assert client.get("/admin/feedback", headers=user).status_code == 403
    items = client.get("/admin/feedback", headers=admin).json()
    assert len(items) == 1
    assert items[0]["message"] == "Add salary tracking"
    assert items[0]["name"] == "Riya" and items[0]["handled"] is False

    assert client.patch(f"/admin/feedback/{items[0]['id']}", json={"handled": True}, headers=user).status_code == 403
    assert client.patch(f"/admin/feedback/{items[0]['id']}", json={"handled": True}, headers=admin).status_code == 200
    assert client.get("/admin/feedback", headers=admin).json()[0]["handled"] is True
    assert client.patch("/admin/feedback/999", json={"handled": True}, headers=admin).status_code == 404


def test_feedback_has_a_daily_limit(client):
    user = signup(client)
    for _ in range(5):
        assert client.post("/feedback", json={"message": "Another idea here"}, headers=user).status_code == 201
    assert client.post("/feedback", json={"message": "One idea too many"}, headers=user).status_code == 429