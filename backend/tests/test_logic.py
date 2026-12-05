"""Tests for the pure logic. They need no database and no web framework."""
from datetime import date, datetime, timezone

import pytest

from app.logic import AppRow, EventRow, compute_stats, reminder_state, reorder_column

TODAY = date(2026, 12, 3)  # a Thursday; its week starts Monday 2026-11-30


def dt(y, m, d):
    return datetime(y, m, d, tzinfo=timezone.utc)


# ---------- reorder_column ----------

def test_reorder_within_column():
    assert reorder_column([1, 2, 3, 4], moving_id=4, index=0) == [4, 1, 2, 3]
    assert reorder_column([1, 2, 3, 4], moving_id=1, index=3) == [2, 3, 4, 1]
    assert reorder_column([1, 2, 3], moving_id=2, index=1) == [1, 2, 3]


def test_reorder_card_from_another_column():
    assert reorder_column([1, 2], moving_id=9, index=1) == [1, 9, 2]
    assert reorder_column([], moving_id=9, index=0) == [9]


@pytest.mark.parametrize("index,expected", [(-5, [9, 1, 2]), (99, [1, 2, 9])])
def test_reorder_index_is_clamped(index, expected):
    assert reorder_column([1, 2], moving_id=9, index=index) == expected


def test_reorder_does_not_change_input():
    ids = [1, 2, 3]
    reorder_column(ids, 3, 0)
    assert ids == [1, 2, 3]


# ---------- compute_stats ----------

def test_stats_empty():
    s = compute_stats([], [], TODAY)
    assert s["total"] == 0
    assert s["interview_rate"] is None and s["offer_rate"] is None
    assert len(s["weekly_applications"]) == 8
    assert all(w["count"] == 0 for w in s["weekly_applications"])


def test_stats_funnel_counts_every_stage_ever_reached():
    apps = [
        AppRow(1, "wishlist", None, dt(2026, 12, 1)),
        AppRow(2, "applied", date(2026, 12, 1), dt(2026, 12, 1)),
        AppRow(3, "rejected", date(2026, 11, 20), dt(2026, 11, 20)),  # reached interview, then rejected
        AppRow(4, "offer", date(2026, 11, 10), dt(2026, 11, 10)),
    ]
    events = [
        EventRow(3, "applied", dt(2026, 11, 20)),
        EventRow(3, "interview", dt(2026, 11, 25)),
        EventRow(3, "rejected", dt(2026, 11, 30)),
        EventRow(4, "applied", dt(2026, 11, 10)),
        EventRow(4, "interview", dt(2026, 11, 15)),
        EventRow(4, "offer", dt(2026, 11, 28)),
    ]
    s = compute_stats(apps, events, TODAY)
    assert s["total"] == 4
    assert s["by_status"] == {"wishlist": 1, "applied": 1, "interview": 0, "offer": 1, "rejected": 1}
    assert s["active"] == 1
    assert s["funnel"] == {"applied": 3, "interview": 2, "offer": 1}
    assert s["interview_rate"] == 66.7
    assert s["offer_rate"] == 33.3


def test_card_dragged_straight_to_offer_counts_in_earlier_stages():
    apps = [AppRow(1, "offer", None, dt(2026, 12, 1))]
    s = compute_stats(apps, [EventRow(1, "offer", dt(2026, 12, 2))], TODAY)
    assert s["funnel"] == {"applied": 1, "interview": 1, "offer": 1}


def test_weekly_buckets_are_zero_filled_and_ordered():
    apps = [
        AppRow(1, "applied", date(2026, 12, 3), dt(2026, 12, 3)),   # this week
        AppRow(2, "applied", date(2026, 12, 1), dt(2026, 12, 1)),   # this week
        AppRow(3, "applied", date(2026, 11, 24), dt(2026, 11, 24)),  # previous week
        AppRow(4, "applied", date(2026, 1, 5), dt(2026, 1, 5)),     # too old, ignored
        AppRow(5, "wishlist", None, dt(2026, 12, 2)),               # never applied, ignored
    ]
    weeks = compute_stats(apps, [], TODAY)["weekly_applications"]
    assert weeks[-1] == {"week_start": "2026-11-30", "count": 2}
    assert weeks[-2] == {"week_start": "2026-11-23", "count": 1}
    assert sum(w["count"] for w in weeks) == 3
    assert [w["week_start"] for w in weeks] == sorted(w["week_start"] for w in weeks)


def test_applied_date_falls_back_to_created_date():
    apps = [AppRow(1, "applied", None, dt(2026, 12, 2))]
    assert compute_stats(apps, [], TODAY)["weekly_applications"][-1]["count"] == 1


# ---------- reminder_state ----------

def test_reminder_state():
    assert reminder_state(None, TODAY) is None
    assert reminder_state(date(2026, 12, 2), TODAY) == "overdue"
    assert reminder_state(TODAY, TODAY) == "today"
    assert reminder_state(date(2026, 12, 4), TODAY) == "upcoming"
