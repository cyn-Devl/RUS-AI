"""Small authenticated HTTP bridge for the RUS neural chat runner.

Run locally with: python -m uvicorn rus_model.api:app --host 127.0.0.1 --port 8000
Set RUS_API_TOKEN, RUS_CHECKPOINT, and RUS_TOKENIZER in the environment.
"""
import hmac
import os
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from rus_model.chat import RUSChat

app = FastAPI(title="RUS Neural Chat API", version="0.1.0")
_chat = None
_checkpoint_step = 0


class Turn(BaseModel):
    role: Literal["user", "rus"]
    text: str = Field(min_length=1, max_length=6000)


class ChatRequest(BaseModel):
    history: list[Turn] = Field(min_length=1, max_length=24)
    max_new_tokens: int = Field(default=160, ge=8, le=256)
    temperature: float = Field(default=0.75, gt=0.05, le=1.5)


def authorize(authorization: str | None = Header(default=None)):
    expected = os.environ.get("RUS_API_TOKEN", "")
    if len(expected) < 24:
        raise HTTPException(status_code=503, detail="RUS_API_TOKEN must be configured with at least 24 characters.")
    supplied = authorization.removeprefix("Bearer ").strip() if authorization else ""
    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")


def get_chat():
    global _chat, _checkpoint_step
    if _chat is not None:
        return _chat
    checkpoint = Path(os.environ.get("RUS_CHECKPOINT", "checkpoints/rus-200m.pt"))
    tokenizer = Path(os.environ.get("RUS_TOKENIZER", "checkpoints/tokenizer-rus-200m.json"))
    if not checkpoint.is_file() or not tokenizer.is_file():
        raise HTTPException(status_code=503, detail="A trained RUS checkpoint and its matching tokenizer are not installed.")
    import torch
    metadata = torch.load(checkpoint, map_location="cpu", weights_only=True)
    step = int(metadata.get("step", 0))
    if step < 1:
        raise HTTPException(status_code=503, detail="The checkpoint has not completed a training step. RUS neural replies are disabled.")
    try:
        _chat = RUSChat(str(checkpoint), str(tokenizer))
    except (ValueError, RuntimeError, OSError) as exc:
        raise HTTPException(status_code=503, detail=f"Could not load the RUS checkpoint: {exc}") from exc
    _checkpoint_step = step
    return _chat


@app.get("/health")
def health():
    checkpoint = Path(os.environ.get("RUS_CHECKPOINT", "checkpoints/rus-200m.pt"))
    tokenizer = Path(os.environ.get("RUS_TOKENIZER", "checkpoints/tokenizer-rus-200m.json"))
    return {
        "service": "rus-neural-chat",
        "checkpoint_present": checkpoint.is_file(),
        "tokenizer_present": tokenizer.is_file(),
        "loaded": _chat is not None,
        "checkpoint_step": _checkpoint_step,
        "neural_ready": _chat is not None and _checkpoint_step > 0,
    }


@app.post("/chat", dependencies=[Depends(authorize)])
def chat(request: ChatRequest):
    if request.history[-1].role != "user":
        raise HTTPException(status_code=422, detail="The final conversation turn must be a user message.")
    runner = get_chat()
    history = [(turn.role, turn.text) for turn in request.history]
    try:
        reply = runner.reply(history, request.max_new_tokens, request.temperature)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=f"RUS could not process this conversation: {exc}") from exc
    return {"reply": reply, "model": "RUS", "checkpoint_step": _checkpoint_step}
