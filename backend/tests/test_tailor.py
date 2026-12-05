"""The tailoring validator must never let invented resume content through."""
import json

import pytest

from app.tailor import validate_tailoring

RESUME = """Trainee Programmer at Sparrow Softech, Ranchi.
- Built backend functionality for eLegalMetrology using Python and Django.
- Integrated AI-powered voice-to-text into Django application workflows.
BCA, Amity University, CGPA 8.18/10, 2026.
"""


def reply(**overrides):
    base = {
        "summary": "Python and Django developer with hands-on backend experience.",
        "changes": [
            {
                "original": "Built backend functionality for eLegalMetrology using Python and Django.",
                "suggested": "Developed Django backend features for the eLegalMetrology platform.",
                "reason": "Matches the Django requirement",
            }
        ],
        "missing_keywords": ["Docker", "REST APIs"],
        "emphasize": ["Voice-to-text integration"],
    }
    base.update(overrides)
    return json.dumps(base)


def test_grounded_suggestions_are_kept():
    out = validate_tailoring(reply(), RESUME)
    assert len(out["changes"]) == 1 and out["dropped"] == 0
    assert out["summary"].startswith("Python and Django")
    assert out["missing_keywords"] == ["Docker", "REST APIs"]


def test_original_must_be_a_real_resume_line():
    fake = {"original": "Led a team of engineers at Google for five years.", "suggested": "Led engineering teams.", "reason": "x"}
    out = validate_tailoring(reply(changes=[fake]), RESUME)
    assert out["changes"] == [] and out["dropped"] == 1


def test_matching_ignores_case_and_whitespace():
    item = {
        "original": "built   backend functionality\nfor eLegalMetrology using python and django.",
        "suggested": "Built Django backend features for eLegalMetrology.",
        "reason": "x",
    }
    assert len(validate_tailoring(reply(changes=[item]), RESUME)["changes"]) == 1


def test_invented_numbers_are_rejected():
    item = {
        "original": "Built backend functionality for eLegalMetrology using Python and Django.",
        "suggested": "Built backend features that cut load time by 40% for 10,000 users.",
        "reason": "x",
    }
    out = validate_tailoring(reply(changes=[item]), RESUME)
    assert out["changes"] == [] and out["dropped"] == 1


def test_numbers_from_the_resume_are_allowed():
    item = {
        "original": "BCA, Amity University, CGPA 8.18/10, 2026.",
        "suggested": "Graduated in 2026 from Amity University with a CGPA of 8.18.",
        "reason": "x",
    }
    assert len(validate_tailoring(reply(changes=[item]), RESUME)["changes"]) == 1


def test_summary_with_invented_numbers_is_removed():
    out = validate_tailoring(reply(summary="Engineer with 5 years of Python experience."), RESUME)
    assert out["summary"] == "" and out["dropped"] == 1


def test_too_short_originals_do_not_count_as_grounded():
    item = {"original": "Django", "suggested": "Expert Django developer", "reason": "x"}
    assert validate_tailoring(reply(changes=[item]), RESUME)["changes"] == []


def test_lists_are_capped_and_cleaned():
    many = [{"original": "Built backend functionality for eLegalMetrology using Python and Django.", "suggested": f"Reworded line {'abcdefghij'[i]}", "reason": "r"} for i in range(10)]
    out = validate_tailoring(reply(changes=many, missing_keywords=[f"k{i}" for i in range(50)] + [""]), RESUME)
    assert len(out["changes"]) == 6
    assert len(out["missing_keywords"]) == 20


def test_wrong_shapes_do_not_crash():
    out = validate_tailoring('{"summary": 5, "changes": "none", "missing_keywords": "x", "emphasize": null}', RESUME)
    assert out == {"summary": "", "changes": [], "missing_keywords": [], "emphasize": [], "dropped": 0}
    out = validate_tailoring('{"changes": [1, "x", null]}', RESUME)
    assert out["dropped"] == 3


def test_unreadable_reply_raises():
    with pytest.raises(ValueError):
        validate_tailoring("sorry, I cannot help", RESUME)
