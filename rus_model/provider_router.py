"""Astral multi-model router for RUS.

Small models rotate for ordinary chat. Complex project requests use a temporary
large-model pool. All credentials remain server-side.
"""
import os
import re
import threading
from typing import Any

import httpx
from fastapi import HTTPException

ASTRAL_ORIGIN = (os.environ.get("ASTRAL_NEXUS_BASE_URL", "https://astralgames.ai/v1").rstrip("/")
                 .removesuffix("/v1"))
API_KEY = (os.environ.get("ASTRAL_NEXUS_API_KEY") or os.environ.get("NEXUS_API_KEY") or "").strip()
_CURSOR = {"small": 0, "large": 0}
_CURSOR_LOCK = threading.Lock()


def _parse_pool(raw: str, defaults: str) -> list[dict[str, str]]:
    entries = []
    for item in (raw or defaults).split(","):
        item = item.strip()
        if not item or ":" not in item:
            continue
        protocol, model = item.split(":", 1)
        protocol, model = protocol.strip().lower(), model.strip()
        if protocol in {"openai", "claude", "gemini"} and model:
            entries.append({"protocol": protocol, "model": model})
    disabled = {x.strip() for x in os.environ.get("ASTRAL_DISABLED_MODELS", "").split(",") if x.strip()}
    return [entry for entry in entries if entry["model"] not in disabled]


SMALL_DEFAULTS = "openai:gpt-5.5,gemini:gemini-4-carbon,claude:claude-fable-5"
LARGE_DEFAULTS = "openai:gpt-6.2-astra,claude:claude-opus-5-5"


def is_complex_request(history: list[dict[str, Any]]) -> bool:
    """Escalate only the current substantial task; ordinary next messages return to small tier."""
    user_turns = [str(t.get("text", "")) for t in history if t.get("role") == "user"]
    if not user_turns:
        return False
    current = user_turns[-1].lower()
    strong_signals = (
        "whole project", "entire project", "full project", "large project",
        "build the app", "build an app", "complete app", "full application",
        "architecture", "system design", "multi-file", "multiple files",
        "refactor", "migrate the", "production-ready", "production ready",
        "debug this codebase", "analyze this codebase", "implement the whole",
        "from scratch", "end-to-end", "end to end",
    )
    if len(current) > 2200 or any(signal in current for signal in strong_signals):
        return True
    code_blocks = current.count("```")
    file_mentions = len(re.findall(r"\b\w+\.(?:py|ts|tsx|js|jsx|lua|sql|json|yaml|yml)\b", current))
    if code_blocks >= 4 or file_mentions >= 5:
        return True
    continuation = current.strip() in {
        "continue", "keep going", "do the rest", "finish it", "finish the project",
        "continue the project", "implement that", "go ahead", "carry on",
    }
    if continuation and len(user_turns) > 1:
        previous = user_turns[-2].lower()
        return any(signal in previous for signal in strong_signals) or len(previous) > 2200
    return False

def configured_model_catalog() -> dict[str, list[dict[str, str]]]:
    return {
        "small": _parse_pool(os.environ.get("ASTRAL_SMALL_MODELS", ""), SMALL_DEFAULTS),
        "large": _parse_pool(os.environ.get("ASTRAL_LARGE_MODELS", ""), LARGE_DEFAULTS),
    }


def model_candidates(history: list[dict[str, Any]], force_large: bool = False) -> tuple[str, list[dict[str, str]]]:
    tier = "large" if force_large or is_complex_request(history) else "small"
    defaults = LARGE_DEFAULTS if tier == "large" else SMALL_DEFAULTS
    variable = "ASTRAL_LARGE_MODELS" if tier == "large" else "ASTRAL_SMALL_MODELS"
    candidates = _parse_pool(os.environ.get(variable, ""), defaults)
    if not candidates and tier == "large":
        tier = "small"
        candidates = _parse_pool(os.environ.get("ASTRAL_SMALL_MODELS", ""), SMALL_DEFAULTS)
    if not candidates:
        raise RuntimeError("No enabled Astral models are configured for the " + tier + " tier.")
    with _CURSOR_LOCK:
        start = _CURSOR[tier] % len(candidates)
        _CURSOR[tier] = (_CURSOR[tier] + 1) % len(candidates)
    return tier, candidates[start:] + candidates[:start]


def _messages_to_claude(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    system = "\n\n".join(str(m.get("content", "")) for m in messages if m.get("role") == "system")
    converted = []
    for message in messages:
        role = message.get("role")
        if role not in {"user", "assistant"}:
            continue
        content = message.get("content", "")
        if isinstance(content, list):
            blocks = []
            for part in content:
                if part.get("type") == "text":
                    blocks.append({"type": "text", "text": part.get("text", "")})
                elif part.get("type") == "image_url":
                    url = part.get("image_url", {}).get("url", "")
                    match = re.match(r"data:(image/(?:jpeg|png|webp));base64,(.+)", url, re.S)
                    if match:
                        blocks.append({"type": "image", "source": {
                            "type": "base64", "media_type": match.group(1), "data": match.group(2)}})
            content = blocks
        converted.append({"role": role, "content": content})
    return system, converted


def _messages_to_gemini(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    system = "\n\n".join(str(m.get("content", "")) for m in messages if m.get("role") == "system")
    converted = []
    for message in messages:
        role = message.get("role")
        if role not in {"user", "assistant"}:
            continue
        parts = []
        content = message.get("content", "")
        if isinstance(content, list):
            for part in content:
                if part.get("type") == "text":
                    parts.append({"text": part.get("text", "")})
                elif part.get("type") == "image_url":
                    url = part.get("image_url", {}).get("url", "")
                    match = re.match(r"data:(image/(?:jpeg|png|webp));base64,(.+)", url, re.S)
                    if match:
                        parts.append({"inline_data": {"mime_type": match.group(1), "data": match.group(2)}})
        else:
            parts.append({"text": str(content)})
        converted.append({"role": "model" if role == "assistant" else "user", "parts": parts})
    return system, converted


async def _post_model(client: httpx.AsyncClient, candidate: dict[str, str],
                      messages: list[dict[str, Any]], api_key: str,
                      max_tokens: int, temperature: float,
                      tools: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    protocol, model = candidate["protocol"], candidate["model"]
    common = {"Content-Type": "application/json"}
    if protocol == "openai":
        headers = {**common, "Authorization": "Bearer " + api_key}
        body: dict[str, Any] = {"model": model, "messages": messages,
                                "max_completion_tokens": max_tokens, "stream": False}
        if tools:
            body.update({"tools": tools, "tool_choice": "auto"})
        response = await client.post(ASTRAL_ORIGIN + "/v1/chat/completions",
                                    headers=headers, json=body)
        response.raise_for_status()
        return response.json()

    if protocol == "claude":
        system, converted = _messages_to_claude(messages)
        headers = {**common, "x-api-key": api_key, "anthropic-version": "2023-06-01"}
        body = {"model": model, "max_tokens": max_tokens, "system": system, "messages": converted}
        response = await client.post(ASTRAL_ORIGIN + "/v1/messages", headers=headers, json=body)
        response.raise_for_status()
        data = response.json()
        text = "".join(block.get("text", "") for block in data.get("content", [])
                       if block.get("type") == "text")
        usage = data.get("usage", {})
        return {"choices": [{"message": {"content": text}}],
                "usage": {"prompt_tokens": usage.get("input_tokens", 0),
                          "completion_tokens": usage.get("output_tokens", 0)}}

    system, converted = _messages_to_gemini(messages)
    headers = {**common, "x-goog-api-key": api_key}
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": converted,
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature}}
    response = await client.post(
        ASTRAL_ORIGIN + "/v1beta/models/" + model + ":generateContent",
        headers=headers, json=body)
    response.raise_for_status()
    data = response.json()
    parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts)
    usage = data.get("usageMetadata", {})
    return {"choices": [{"message": {"content": text}}],
            "usage": {"prompt_tokens": usage.get("promptTokenCount", 0),
                      "completion_tokens": usage.get("candidatesTokenCount", 0)}}


async def generate_with_rotation(history: list[dict[str, Any]], messages: list[dict[str, Any]],
                                 max_tokens: int, temperature: float, tools: list[dict[str, Any]] | None = None,
                                 force_large: bool = False) -> tuple[dict[str, Any], dict[str, str], str]:
    if not API_KEY:
        raise RuntimeError("Astral API key is not configured on the RUS server.")
    tier, candidates = model_candidates(history, force_large=force_large)
    # Fail closed when the account balance is negative; balance checks do not generate billable tokens.
    if os.environ.get("ASTRAL_CHECK_BALANCE", "true").lower() in {"1", "true", "yes"}:
        async with httpx.AsyncClient(timeout=httpx.Timeout(12, connect=8)) as balance_client:
            balance_response = await balance_client.get(
                ASTRAL_ORIGIN + "/v1/balance",
                headers={"Authorization": "Bearer " + API_KEY})
            balance_response.raise_for_status()
            points = float(balance_response.json().get("points", "0"))
            if points <= 0:
                raise HTTPException(status_code=402, detail="Astral balance is not positive. RUS stopped before sending a billable model request.")

    errors = []
    async with httpx.AsyncClient(timeout=httpx.Timeout(120, connect=12)) as client:
        for index, candidate in enumerate(candidates):
            try:
                result = await _post_model(client, candidate, messages, API_KEY,
                                            max_tokens, temperature,
                                            tools if candidate["protocol"] == "openai" else None)
                message = result.get("choices", [{}])[0].get("message", {})
                if not str(message.get("content") or "").strip() and not message.get("tool_calls"):
                    raise ValueError("Model returned an empty response.")
                return result, candidate, tier
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                errors.append(candidate["model"] + ": HTTP " + str(status))
                # Do not fan out on exhausted credits or invalid shared credentials.
                if status in {401, 402}:
                    break
                # Model permissions, rate limits and temporary upstream failures may differ by model.
                if status not in {403, 404, 408, 409, 422, 429, 500, 502, 503, 504}:
                    break
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                # An ambiguous timeout may have completed and charged; do not blindly retry it.
                raise RuntimeError("The request to " + candidate["model"] +
                                   " timed out; RUS stopped rather than risk duplicate charges.") from exc
            except (ValueError, KeyError, IndexError) as exc:
                errors.append(candidate["model"] + ": " + str(exc)[:120])
    raise RuntimeError("No model in the " + tier + " rotation could answer. " + "; ".join(errors[:4]))
