"""Tests for the admin usage analytics. Pure logic, no database or web framework."""
from datetime import date, datetime, timezone

from app.analytics import ACTIVITY_KINDS, UsageRow, UserRow, compute_overview

TODAY = date(2026, 12, 3)  # Thursday; this week starts Monday 2026-11-30


def at(y, m, d, hour=10):
    return datetime(y, m, d, hour, tzinfo=timezone.utc)


def overview(users=(), events=(), feature_counts=None, total_apps=0):
    return compute_overview(list(users), list(events), feature_counts or {}, total_apps, TODAY)


def test_empty_overview():
    o = overview()
    assert o["total_users"] == 0
    assert o["active_today"] == o["active_7d"] == o["active_30d"] == 0
    assert len(o["signups_per_week"]) == 8
    assert len(o["daily_activity"]) == 14
    assert o["feature_usage"] == {k: 0 for k in ACTIVITY_KINDS}


def test_new_users_windows_and_weekly_signups():
    users = [
        UserRow(1, at(2026, 12, 3)),   # today
        UserRow(2, at(2026, 11, 28)),  # 5 days ago
        UserRow(3, at(2026, 11, 20)),  # 13 days ago
        UserRow(4, at(2026, 10, 1)),   # older than 30 days
    ]
    o = overview(users)
    assert o["total_users"] == 4
    assert o["new_users_7d"] == 2
    assert o["new_users_30d"] == 3
    weeks = {w["week_start"]: w["count"] for w in o["signups_per_week"]}
    assert weeks["2026-11-30"] == 1  # the signup today
    assert weeks["2026-11-23"] == 1  # 28 Nov (Saturday)
    assert weeks["2026-11-16"] == 1  # 20 Nov
    assert [w["week_start"] for w in o["signups_per_week"]] == sorted(weeks)


def test_active_users_are_distinct_people_not_events():
    events = [
        UsageRow(1, "login", at(2026, 12, 3, 8)),
        UsageRow(1, "application_moved", at(2026, 12, 3, 9)),  # same person, same day
        UsageRow(2, "login", at(2026, 12, 1)),
        UsageRow(3, "login", at(2026, 11, 10)),
    ]
    o = overview(events=events)
    assert o["active_today"] == 1
    assert o["active_7d"] == 2
    assert o["active_30d"] == 3


def test_signup_alone_is_not_activity_and_anonymous_events_are_ignored():
    events = [UsageRow(1, "signup", at(2026, 12, 3)), UsageRow(None, "login", at(2026, 12, 3))]
    o = overview(events=events)
    assert o["active_today"] == 0


def test_daily_activity_is_ordered_and_counts_logins():
    events = [
        UsageRow(1, "login", at(2026, 12, 3)),
        UsageRow(1, "login", at(2026, 12, 3, 15)),
        UsageRow(2, "application_created", at(2026, 12, 2)),
    ]
    daily = overview(events=events)["daily_activity"]
    assert daily[-1] == {"date": "2026-12-03", "active_users": 1, "logins": 2}
    assert daily[-2] == {"date": "2026-12-02", "active_users": 1, "logins": 0}
    assert daily[0]["date"] == "2026-11-20"


def test_feature_usage_and_totals_are_passed_through():
    o = overview(feature_counts={"login": 5, "tips_used": 2, "signup": 9}, total_apps=12)
    assert o["total_applications"] == 12
    assert o["feature_usage"]["login"] == 5 and o["feature_usage"]["tips_used"] == 2
    assert o["feature_usage"]["application_created"] == 0
    assert "signup" not in o["feature_usage"]
