"""Quota and API contract tests for the RUS token economy."""
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

import rus_model.api as api
from rus_model.api import ChatRequest, Turn


def test_accepts_long_context_memory_and_full_output_budget():
    request = ChatRequest(
        history=[Turn(role="user", text="x" * 20000)],
        personal_memory=["The user is building RUS."],
        max_new_tokens=4096,
    )
    assert len(request.history[-1].text) == 20000
    assert request.personal_memory == ["The user is building RUS."]
    assert request.max_new_tokens == 4096


def test_rejects_history_over_the_supported_limit():
    with pytest.raises(ValidationError):
        ChatRequest(history=[Turn(role="user", text="hello")] * 41)


def test_rejects_output_budget_above_the_supported_limit():
    with pytest.raises(ValidationError):
        ChatRequest(history=[Turn(role="user", text="hello")], max_new_tokens=4097)


def _use_test_db(monkeypatch, tmp_path, now=1_800_000_000):
    monkeypatch.setattr(api, "USAGE_DB", tmp_path / "rus-quota-test.sqlite3")
    monkeypatch.setattr(api.time, "time", lambda: now)
    return lambda value: monkeypatch.setattr(api.time, "time", lambda: value)


def test_signed_in_quota_is_75_per_25_minutes(monkeypatch, tmp_path):
    set_time = _use_test_db(monkeypatch, tmp_path)
    for _ in range(75):
        quota, _ = api._reserve_message_quota("user:test", 100)
    assert quota["limit"] == 75
    assert quota["remaining"] == 0
    with pytest.raises(HTTPException) as error:
        api._reserve_message_quota("user:test", 100)
    assert error.value.status_code == 429
    assert error.value.detail["retry_after_seconds"] > 0
    set_time(1_800_001_501)
    quota, _ = api._reserve_message_quota("user:test", 100)
    assert quota["remaining"] == 74


def test_daily_limit_is_140_even_after_short_window_resets(monkeypatch, tmp_path):
    set_time = _use_test_db(monkeypatch, tmp_path)
    for _ in range(75):
        api._reserve_message_quota("user:daily", 100)
    set_time(1_800_001_501)
    for _ in range(65):
        api._reserve_message_quota("user:daily", 100)
    with pytest.raises(HTTPException) as error:
        api._reserve_message_quota("user:daily", 100)
    assert error.value.status_code == 429
    assert error.value.detail["daily_limit"] == 140


def test_large_messages_cost_three_rus_tokens(monkeypatch, tmp_path):
    _use_test_db(monkeypatch, tmp_path)
    quota, event_id = api._reserve_message_quota("user:large", api.RUS_LARGE_MESSAGE_CHARS)
    assert quota["used"] == 3
    finalized = api._finalize_message_quota("user:large", event_id, 4)
    assert finalized["used"] == 4
    assert finalized["remaining"] == 71


def test_in_flight_request_finishes_and_charges_generation_time(monkeypatch, tmp_path):
    _use_test_db(monkeypatch, tmp_path)
    quota, event_id = api._reserve_message_quota("user:active", 100)
    assert quota["remaining"] == 74
    # Finalization happens only after generation, so the active response is not interrupted.
    final = api._finalize_message_quota("user:active", event_id, 8)
    assert final["used"] == 3
    assert final["remaining"] == 72


def test_guest_device_id_can_authorize_without_a_shared_app_secret():
    device_id = "rus-installation-id-123456789"
    assert api._guest_account_key(device_id) == "guest:" + api._hash(device_id)
    assert api._guest_account_key(None) is None
    assert api._guest_account_key("short") is None


def test_supabase_anonymous_users_receive_guest_quota_identity():
    assert api._supabase_account_key({"id": "anon-123", "is_anonymous": True}) == "guest:" + api._hash("anon-123")


def test_supabase_permanent_users_receive_account_identity():
    assert api._supabase_account_key({"id": "user-456", "is_anonymous": False}) == "user:user-456"


def test_guest_limit_remains_five_per_day(monkeypatch, tmp_path):
    _use_test_db(monkeypatch, tmp_path)
    for _ in range(5):
        quota, _ = api._reserve_message_quota("guest:device", 100)
    assert quota["remaining"] == 0
    with pytest.raises(HTTPException):
        api._reserve_message_quota("guest:device", 100)
