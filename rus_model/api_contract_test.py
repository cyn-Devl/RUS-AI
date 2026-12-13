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



def test_astral_nexus_provider_config_uses_server_side_credentials(monkeypatch):
    monkeypatch.setenv("RUS_PROVIDER", "astral")
    monkeypatch.setenv("ASTRAL_NEXUS_BASE_URL", "https://astralgames.ai/v1")
    monkeypatch.setenv("ASTRAL_NEXUS_MODEL", "gpt-6-astra")
    monkeypatch.setenv("ASTRAL_NEXUS_API_KEY", "test-only-server-key")
    monkeypatch.delenv("QWEN_API_KEY", raising=False)

    base, model, key, backend = api._qwen_config()
    assert base == "https://astralgames.ai/v1"
    assert model == "gpt-6-astra"
    assert key == "test-only-server-key"
    assert backend == "openai"

    status = api.health()
    assert status["provider"] == "astral-nexus"
    assert status["provider_configured"] is True
    assert status["provider_api_key_configured"] is True
    assert status["mcp_tools_supported"] is True
    assert status["ready"] is True


def test_nexus_alias_credentials_are_accepted(monkeypatch):
    monkeypatch.setenv("RUS_PROVIDER", "nexus")
    monkeypatch.delenv("ASTRAL_NEXUS_API_KEY", raising=False)
    monkeypatch.setenv("NEXUS_API_KEY", "test-nexus-alias-key")
    monkeypatch.setenv("NEXUS_BASE_URL", "https://nexus.example/v1")
    monkeypatch.setenv("NEXUS_MODEL", "gpt-6-sol")

    base, model, key, backend = api._qwen_config()
    assert base == "https://nexus.example/v1"
    assert model == "gpt-6-sol"
    assert key == "test-nexus-alias-key"
    assert backend == "openai"
    status = api.health()
    assert status["provider_configured"] is True
    assert status["ready"] is True


def test_qwen_provider_remains_available_when_selected(monkeypatch):
    monkeypatch.setenv("RUS_PROVIDER", "qwen")
    monkeypatch.setenv("QWEN_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("QWEN_MODEL", "qwen-test-model")
    monkeypatch.setenv("QWEN_API_KEY", "test-only-qwen-key")

    base, model, key, backend = api._qwen_config()
    assert base == "https://example.test/v1"
    assert model == "qwen-test-model"
    assert key == "test-only-qwen-key"
    assert backend == "openai"


def test_astral_router_rotates_small_models_and_escalates_complex_work(monkeypatch):
    import rus_model.provider_router as router

    monkeypatch.setenv("ASTRAL_SMALL_MODELS", "openai:gpt-5.5,gemini:gemini-4-carbon,claude:claude-fable-5")
    monkeypatch.setenv("ASTRAL_LARGE_MODELS", "openai:gpt-6.2-astra,claude:claude-opus-5-5")
    monkeypatch.delenv("ASTRAL_DISABLED_MODELS", raising=False)
    router._CURSOR["small"] = 0
    history = [{"role": "user", "text": "Explain what a Python list is."}]
    tier1, first = router.model_candidates(history)
    tier2, second = router.model_candidates(history)
    assert tier1 == tier2 == "small"
    assert first[0]["model"] != second[0]["model"]

    project = [{"role": "user", "text": "Build the whole project with a multi-file architecture and refactor the backend."}]
    large_tier, large = router.model_candidates(project)
    assert large_tier == "large"
    assert large[0]["model"] in {"gpt-6.2-astra", "claude-opus-5-5"}


def test_astral_router_can_disable_individual_models(monkeypatch):
    import rus_model.provider_router as router

    monkeypatch.setenv("ASTRAL_SMALL_MODELS", "openai:gpt-5.5,gemini:gemini-4-carbon")
    monkeypatch.setenv("ASTRAL_DISABLED_MODELS", "gpt-5.5")
    catalog = router.configured_model_catalog()
    assert [item["model"] for item in catalog["small"]] == ["gemini-4-carbon"]
