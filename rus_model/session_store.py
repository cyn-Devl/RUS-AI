"""Persistent, local conversation history for RUS.

History is stored as plain UTF-8 JSON on the user's device. It is not uploaded.
"""
import json
from pathlib import Path

VALID_ROLES = {"user", "rus"}


def load_history(path):
    path = Path(path)
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read RUS conversation file: {path}") from exc
    if not isinstance(payload, list):
        raise ValueError("RUS conversation file must contain a list of messages.")
    history = []
    for item in payload:
        if not isinstance(item, dict) or item.get("role") not in VALID_ROLES:
            raise ValueError("RUS conversation file contains an invalid message.")
        message = item.get("content")
        if not isinstance(message, str) or not message.strip():
            raise ValueError("RUS conversation file contains an empty or invalid message.")
        history.append((item["role"], message))
    return history


def save_history(path, history):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = []
    for role, content in history:
        if role not in VALID_ROLES or not isinstance(content, str) or not content.strip():
            raise ValueError("Cannot save an invalid RUS conversation message.")
        payload.append({"role": role, "content": content})
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def clear_history(path):
    path = Path(path)
    if path.exists():
        path.unlink()
