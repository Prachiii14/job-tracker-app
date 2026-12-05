import time

from app.security import (
    DUMMY_HASH,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

SECRET = "x" * 40


def test_password_round_trip():
    stored = hash_password("correct horse battery")
    assert stored.startswith("scrypt$")
    assert "correct horse" not in stored
    assert verify_password("correct horse battery", stored)
    assert not verify_password("wrong password", stored)


def test_same_password_gets_different_hashes():
    assert hash_password("same-password") != hash_password("same-password")


def test_malformed_stored_hash_is_rejected_not_crashing():
    for bad in ["", "plain", "bcrypt$a$b", "scrypt$%%%$%%%", "a$b"]:
        assert verify_password("x", bad) is False


def test_dummy_hash_never_matches_real_input():
    assert verify_password("anything", DUMMY_HASH) is False


def test_token_round_trip():
    token = create_access_token(42, secret=SECRET)
    assert decode_access_token(token, secret=SECRET) == 42


def test_token_with_wrong_secret_or_garbage_is_rejected():
    token = create_access_token(42, secret=SECRET)
    assert decode_access_token(token, secret="y" * 40) is None
    assert decode_access_token("not.a.token", secret=SECRET) is None
    assert decode_access_token("", secret=SECRET) is None


def test_expired_token_is_rejected():
    token = create_access_token(42, secret=SECRET, minutes=-1)
    assert decode_access_token(token, secret=SECRET) is None


def test_reset_tokens_are_random_and_only_the_hash_is_stored():
    from app.security import hash_reset_token, new_reset_token

    t1, h1 = new_reset_token()
    t2, h2 = new_reset_token()
    assert t1 != t2 and h1 != h2 and len(h1) == 64
    assert h1 == hash_reset_token(t1) and t1 not in h1


def test_expiry_handles_naive_and_aware_datetimes():
    from datetime import datetime, timedelta, timezone

    from app.security import is_expired

    now = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)
    assert is_expired(datetime(2026, 12, 5, 11, 59), now)  # naive = UTC, as SQLite returns it
    assert not is_expired(datetime(2026, 12, 5, 12, 1), now)
    assert is_expired(now - timedelta(seconds=1), now) and not is_expired(now + timedelta(minutes=5), now)