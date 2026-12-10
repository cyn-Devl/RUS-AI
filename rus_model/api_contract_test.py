"""RUS chat API contract tests for the 0.0.4-FW request envelope."""
import pytest
from pydantic import ValidationError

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
