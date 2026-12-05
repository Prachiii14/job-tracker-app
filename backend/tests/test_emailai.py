from datetime import date

import pytest

from app.emailai import parse_analysis
from app.jsonutil import extract_json

TODAY = date(2026, 12, 4)


def parse(payload: str):
    return parse_analysis(payload, TODAY)


def test_valid_reply():
    out = parse(
        '{"type": "assessment", "company": "Deloitte", "role": "Analyst", "deadline": "2026-12-10",'
        ' "deadline_note": "Finish the online test", "summary": "Assessment invite."}'
    )
    assert out == {
        "type": "assessment",
        "company": "Deloitte",
        "role": "Analyst",
        "deadline": "2026-12-10",
        "deadline_note": "Finish the online test",
        "summary": "Assessment invite.",
    }


def test_code_fence_and_extra_text_are_ignored():
    out = parse('Here you go:\n```json\n{"type": "offer", "company": "Acme"}\n```\nThanks!')
    assert out["type"] == "offer" and out["company"] == "Acme"
    assert out["deadline"] is None and out["summary"] == ""


def test_unknown_type_becomes_other():
    assert parse('{"type": "newsletter"}')["type"] == "other"
    assert parse('{"type": 5}')["type"] == "other"


@pytest.mark.parametrize("deadline", ["10 Dec", "2026-13-45", "tomorrow", 20261210, None, "2031-01-01", "2020-01-01"])
def test_bad_or_unreasonable_deadlines_become_none(deadline):
    import json

    assert parse(json.dumps({"type": "assessment", "deadline": deadline}))["deadline"] is None


def test_a_recent_past_deadline_is_kept():
    assert parse('{"type": "assessment", "deadline": "2026-12-01"}')["deadline"] == "2026-12-01"


def test_text_fields_are_cleaned_and_capped():
    out = parse('{"company": "  Acme   Corp \\n", "role": "' + "x" * 500 + '", "summary": ""}')
    assert out["company"] == "Acme Corp"
    assert len(out["role"]) == 200
    assert parse('{"company": 12, "role": ""}')["company"] is None
    assert parse('{"company": 12, "role": ""}')["role"] is None


@pytest.mark.parametrize("garbage", ["", "no json here", "{broken", "[1, 2, 3]", None])
def test_unreadable_replies_raise(garbage):
    with pytest.raises(ValueError):
        parse(garbage)


def test_extract_json_takes_the_outer_object():
    assert extract_json('x {"a": {"b": 1}} y') == {"a": {"b": 1}}
