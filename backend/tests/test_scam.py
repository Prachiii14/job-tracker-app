"""Scam-risk rules. Pure logic, no network."""
import pytest

from app.scam import assess, find_sender_in_text, parse_sender, registrable_domain


def codes(result):
    return {r["code"] for r in result["reasons"]}


def run(sender, text, company=None, **kw):
    return assess(parse_sender(sender), text, company, **kw)


# ---------- helpers ----------

@pytest.mark.parametrize(
    "domain,expected",
    [
        ("deloitte.com", "deloitte.com"),
        ("mail.deloitte.com", "deloitte.com"),
        ("mail.deloitte.co.in", "deloitte.co.in"),
        ("careers.tcs.com", "tcs.com"),
        ("hackerrank.com.verify-now.xyz", "verify-now.xyz"),
    ],
)
def test_registrable_domain(domain, expected):
    assert registrable_domain(domain) == expected


def test_parse_sender_variants():
    assert parse_sender("Asha HR <HR@Deloitte.com>") == ("Asha HR", "hr@deloitte.com")
    assert parse_sender("hr@deloitte.com") == ("", "hr@deloitte.com")
    assert parse_sender("not an email") is None
    assert parse_sender("") is None and parse_sender(None) is None


def test_find_sender_in_text():
    text = "Subject: Test\nFrom: Recruiter <jobs@acme.com>\nTo: me@x.com\n\nHello"
    assert find_sender_in_text(text) == "Recruiter <jobs@acme.com>"
    assert find_sender_in_text("no header here") is None


# ---------- real-looking emails ----------

def test_assessment_from_known_platform_is_ok():
    r = run("HackerRank <no-reply@hackerrank.com>", "Your Deloitte assessment is ready. Complete it within 48 hours.", "Deloitte")
    assert r["level"] == "looks_ok" and r["score"] == 0
    assert any("hiring platform" in p for p in r["positives"])


def test_sender_domain_matching_company_is_positive():
    r = run("hr@deloitte.com", "We would like to invite you for an interview next week.", "Deloitte Touche Tohmatsu India")
    assert r["level"] == "looks_ok"
    assert any("matches the company" in p for p in r["positives"])


def test_acronym_domain_is_not_flagged():
    r = run("recruit@tcs.com", "Please attend the interview.", "Tata Consultancy Services")
    assert "domain_mismatch" not in codes(r) and "lookalike" not in codes(r)


def test_urgency_alone_is_only_a_note():
    r = run("hr@deloitte.com", "Reply immediately to confirm your slot.", "Deloitte")
    assert codes(r) == {"urgency"} and r["level"] == "looks_ok"


# ---------- scams ----------

def test_fee_from_free_mail_is_likely_scam():
    r = run(
        "HR Team <hr.deloitte.careers@gmail.com>",
        "You are selected. Pay a registration fee of Rs 2,500 and message us on WhatsApp.",
        "Deloitte",
    )
    assert r["level"] == "likely_scam"
    assert {"free_mail", "payment", "messaging"} <= codes(r)


def test_fee_request_alone_is_enough_to_flag():
    r = run("hr@deloitte.com", "A refundable deposit is required before joining.", "Deloitte")
    assert r["level"] == "likely_scam" and "payment" in codes(r)


def test_lookalike_domain_with_odd_tld():
    r = run("careers@deloitte-hiring.xyz", "Please confirm your interview slot.", "Deloitte")
    assert {"lookalike", "odd_tld"} <= codes(r)
    assert r["level"] == "suspicious"


def test_platform_name_inside_a_longer_domain_is_not_trusted():
    r = run("test@hackerrank.com.verify-now.xyz", "Start your test.", "Deloitte")
    assert not r["positives"]
    assert "domain_mismatch" in codes(r) or "lookalike" in codes(r)


def test_new_domain_is_suspicious_on_its_own():
    r = run("hr@acme.com", "Interview invite.", "Acme", domain_age_days=10)
    assert codes(r) == {"new_domain"} and r["level"] == "suspicious"


def test_new_lookalike_domain_is_likely_scam():
    r = run("hr@acmejobs.com", "Interview invite.", "Acme", domain_age_days=10)
    assert {"lookalike", "new_domain"} <= codes(r) and r["level"] == "likely_scam"


def test_old_domain_is_a_positive():
    r = run("hr@acme.com", "Interview invite.", "Acme", domain_age_days=3000)
    assert any("years old" in p for p in r["positives"])


def test_domain_that_does_not_exist():
    r = run("hr@acme-jobs-portal.com", "Interview invite.", "Acme", domain_resolves=False)
    assert "no_website" in codes(r)


def test_unknown_lookup_results_add_no_penalty():
    r = run("hr@acme.com", "Interview invite.", "Acme", domain_age_days=None, domain_resolves=None)
    assert r["level"] == "looks_ok" and r["score"] == 0


def test_otp_request_is_flagged():
    r = run("hr@acme.com", "Share the OTP you receive to complete verification.", "Acme")
    assert "sensitive_strong" in codes(r) and r["level"] == "suspicious"


def test_unrealistic_promise_and_short_link():
    r = run("hr@acme.com", "Guaranteed job, no interview! Apply at https://bit.ly/abc123", "Acme")
    assert {"unrealistic", "short_link"} <= codes(r) and r["level"] == "likely_scam"


def test_missing_sender_still_checks_the_text_and_says_so():
    r = assess(None, "Pay the registration fee today.", None)
    assert "payment" in codes(r)
    assert r["notes"]


def test_result_always_has_advice_and_consistent_score():
    r = run("a@gmail.com", "hello there", "Acme")
    assert r["advice"]
    assert r["score"] == sum(x["weight"] for x in r["reasons"])
