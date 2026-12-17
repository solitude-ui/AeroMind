"""Persistent chat memory shared by all chat providers (Gemini, Groq, offline).

Every chat turn is saved to a JSON file keyed by session_id. Any provider can
read the history and continue the conversation without losing context, even
after a backend restart or a provider switch.
"""

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "chat_memory.json"
MAX_MESSAGES = 40

_lock = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load() -> dict[str, Any]:
    if not DATA_PATH.exists():
        return {}
    try:
        data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (ValueError, OSError):
        return {}


def _save(data: dict[str, Any]) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(DATA_PATH)


def load_history(session_id: str) -> list[dict[str, str]]:
    """Return stored user/assistant messages for a session, oldest first."""
    with _lock:
        record = _load().get(session_id) or {}
    messages = record.get("messages") or []
    return [
        {"role": m["role"], "content": m["content"]}
        for m in messages
        if isinstance(m, dict)
        and m.get("role") in ("user", "assistant")
        and isinstance(m.get("content"), str)
        and m["content"].strip()
    ]


def append_turn(
    session_id: str,
    user_message: str,
    assistant_message: str,
    provider: str | None = None,
    tools_used: list[str] | None = None,
    sources: list[dict[str, Any]] | None = None,
) -> None:
    """Save one user + assistant exchange to the session memory."""
    if not session_id.strip():
        return
    now = _now()
    with _lock:
        data = _load()
        record = data.get(session_id) or {"messages": [], "created_at": now}
        messages = record.get("messages") or []
        messages.append({"role": "user", "content": user_message, "at": now})
        messages.append(
            {
                "role": "assistant",
                "content": assistant_message,
                "at": now,
                "provider": provider,
                "tools_used": tools_used or [],
                "sources": sources or [],
            }
        )
        record["messages"] = messages[-MAX_MESSAGES:]
        record["provider"] = provider
        record["updated_at"] = now
        data[session_id] = record
        _save(data)


def clear_history(session_id: str) -> None:
    with _lock:
        data = _load()
        if session_id in data:
            del data[session_id]
            _save(data)
