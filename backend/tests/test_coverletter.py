import pytest

from app.coverletter import validate_letter

RESUME = "Built the eLegalMetrology backend with Python and Django. BCA, CGPA 8.18, 2026."
JD = "Django developer wanted. 2 years preferred."
LETTER = (
    "Dear Hiring Manager,\n\n"
    "I am excited to apply for the Developer role at Acme. I built the eLegalMetrology backend with Python and Django.\n\n"
    "I graduated in 2026 with a CGPA of 8.18 and would welcome the chance to grow with your team.\n\n"
    "Sincerely,\n[Your name]"
)


def check(raw, **kw):
    return validate_letter(raw, kw.get("resume", RESUME), kw.get("jd", JD), "Acme", "Developer")


def test_grounded_letter_is_kept_whole():
    out = check(LETTER)
    assert out["dropped"] == 0 and out["letter"].startswith("Dear Hiring Manager,") and out["letter"].endswith("[Your name]")


def test_sentences_with_invented_numbers_are_removed():
    bad = LETTER.replace("I built the eLegalMetrology", "I led 40 engineers and built the eLegalMetrology")
    out = check(bad)
    assert out["dropped"] == 1
    assert "40" not in out["letter"] and "excited to apply" in out["letter"]


def test_numbers_from_the_job_post_are_allowed():
    assert check(LETTER + "\n\nI know you prefer 2 years of experience.")["dropped"] == 0


def test_markdown_and_code_fences_are_stripped():
    out = check("```text\n" + LETTER.replace("Dear", "**Dear") + "\n```")
    assert "*" not in out["letter"] and "`" not in out["letter"]


def test_empty_or_useless_replies_raise():
    for raw in ["", "short", None]:
        with pytest.raises(ValueError):
            check(raw)
    with pytest.raises(ValueError):
        check("I have 99 years of experience in 77 fields. I led 55 teams of 66 people. " * 3)