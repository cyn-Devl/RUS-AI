"""Contract tests for RUS API request limits and memory context."""
from pydantic import ValidationError
from rus_model.api import ChatRequest, Turn


def test_chat_accepts_long_luau_prompt_and_large_output_budget():
    request = ChatRequest(history=[Turn(role="user", text="x" * 20000)], max_new_tokens=4096)
    assert len(request.history[-1].text) == 20000
    assert request.max_new_tokens == 4096


def test_chat_accepts_saved_personal_memory():
    request = ChatRequest(history=[Turn(role="user", text="What did I ask you to remember?")], personal_memory=["I am building RUS."])
    assert request.personal_memory == ["I am building RUS."]


def test_chat_rejects_output_budget_above_supported_limit():
    try:
        ChatRequest(history=[Turn(role="user", text="Hello")], max_new_tokens=4097)
    except ValidationError:
        return
    raise AssertionError("Expected max_new_tokens above 4096 to be rejected")
