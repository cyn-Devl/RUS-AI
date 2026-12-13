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


def test_default_generation_budget_is_reduced_for_strict_tpm():
    request = ChatRequest(history=[Turn(role="user", text="hello")])
    assert request.max_new_tokens == 1024


def test_prompt_budget_drops_old_context_before_truncating_latest_turn():
    messages = [
        {"role": "system", "content": "system instructions"},
        {"role": "user", "content": "old context " * 3000},
        {"role": "assistant", "content": "old reply " * 3000},
        {"role": "user", "content": "Please inspect this MCP result " + ("result " * 3000)},
    ]
    fitted = api._fit_messages_to_budget(messages, budget=900)
    assert len(fitted) <= 2
    assert fitted[0]["role"] == "system"
    assert fitted[-1]["role"] == "user"
    assert len(fitted[-1]["content"]) < len(messages[-1]["content"])


def test_mcp_tool_selection_is_relevant_and_bounded():
    tools = [
        api.McpToolContext(server_name="rustudio", name="get_explorer",
                           description="Read Roblox Studio Explorer tree",
                           input_schema={"type": "object", "properties": {}}),
        api.McpToolContext(server_name="rustudio", name="play_test",
                           description="Run the Roblox game in play mode",
                           input_schema={"type": "object", "properties": {}}),
        api.McpToolContext(server_name="rustudio", name="delete_instance",
                           description="Delete a selected instance",
                           input_schema={"type": "object", "properties": {}}),
    ]
    selected = api._select_mcp_tools(tools, "inspect the Explorer tree")
    assert selected
    assert selected[0].name == "get_explorer"
    assert len(selected) <= 12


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



def test_nexus_routes_simple_questions_to_fast_model(monkeypatch):
    monkeypatch.setenv("NEXUS_BASE_URL", "https://nexus.example/v1")
    monkeypatch.setenv("NEXUS_FAST_MODEL", "llm:openai:gpt-6-sol")
    model, route, output_limit = api._route_model("What is a variable?", "fallback")
    assert model == "llm:openai:gpt-6-sol"
    assert route == "fast"
    assert output_limit == 640


def test_nexus_routes_roblox_code_to_opus(monkeypatch):
    monkeypatch.setenv("NEXUS_BASE_URL", "https://nexus.example/v1")
    monkeypatch.setenv("NEXUS_CODE_MODEL", "llm:claude:claude-opus-5")
    model, route, output_limit = api._route_model("Write a Roblox Luau script for a sprint system.", "fallback")
    assert model == "llm:claude:claude-opus-5"
    assert route == "coding"
    assert output_limit == 2400


def test_nexus_routes_complex_planning_to_astra(monkeypatch):
    monkeypatch.setenv("NEXUS_BASE_URL", "https://nexus.example/v1")
    monkeypatch.setenv("NEXUS_REASONING_MODEL", "llm:openai:gpt-6-astra")
    model, route, output_limit = api._route_model("Compare the architecture and design a multi-step system.", "fallback")
    assert model == "llm:openai:gpt-6-astra"
    assert route == "reasoning"
    assert output_limit == 1800


def test_legacy_provider_does_not_receive_nexus_model_ids(monkeypatch):
    monkeypatch.delenv("NEXUS_BASE_URL", raising=False)
    model, route, output_limit = api._route_model("Write a Roblox script.", "legacy-model")
    assert model == "legacy-model"
    assert route == "default"
    assert output_limit == 900



def test_nexus_routes_roblox_asset_building_to_fable(monkeypatch):
    monkeypatch.setenv("NEXUS_BASE_URL", "https://nexus.example/v1")
    monkeypatch.setenv("NEXUS_CREATIVE_MODEL", "llm:claude:claude-fable-5")
    model, route, output_limit = api._route_model("Create a 3D character model in Roblox Studio.", "fallback")
    assert model == "llm:claude:claude-fable-5"
    assert route == "creative"
    assert output_limit == 2000
