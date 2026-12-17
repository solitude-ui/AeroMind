# """Groq chat client (OpenAI-compatible API) used as fallback when Gemini fails or is slow.
# Supports streaming tokens and tool calling with the same tools as the Gemini agent.


import json
import os
from pathlib import Path
from typing import Any, Iterator

import httpx
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / "backend" / "app" / "api" / ".env")
load_dotenv(PROJECT_ROOT / "backend" / ".env")

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MAX_TOOL_ROUNDS = 4
MAX_TOOL_RESULT_CHARS = 6000


def _api_key() -> str:
    return (os.getenv("GROQ_API_KEY") or os.getenv("GROQ_API") or "").strip()


def groq_available() -> bool:
    return bool(_api_key())


def _model() -> str:
    return os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {_api_key()}",
        "Content-Type": "application/json",
    }


def _messages(messages: list[dict[str, str]], system_prompt: str) -> list[dict[str, str]]:
    return [{"role": "system", "content": system_prompt}, *messages]


def _tool_defs() -> list[dict[str, Any]]:
    """Convert the LangChain tools into OpenAI/Groq function definitions."""
    from .tools import tools as agent_tools

    defs: list[dict[str, Any]] = []
    for tool in agent_tools:
        schema: Any = None
        try:
            schema = tool.tool_call_schema.model_json_schema()
        except Exception:
            schema = getattr(tool, "args_schema", None)
            if hasattr(schema, "model_json_schema"):
                schema = schema.model_json_schema()
        if not isinstance(schema, dict):
            schema = {}
        schema = {
            key: schema[key]
            for key in ("type", "properties", "required", "additionalProperties")
            if key in schema
        }
        if "type" not in schema:
            schema["type"] = "object"
        if "properties" not in schema:
            schema["properties"] = {}
        defs.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or tool.name,
                    "parameters": schema,
                },
            }
        )
    return defs


def _normalize_search_args(args: dict[str, Any], user_text: str) -> dict[str, Any]:
    """Clean locations and fix past-year dates before search_flights runs."""
    from .location_normalizer import normalize_date, normalize_location, resolve_past_date

    cleaned = dict(args)
    for field in ("origin", "destination"):
        raw = cleaned.get(field)
        if raw:
            code, _ = normalize_location(str(raw))
            if code:
                cleaned[field] = code
    raw_date = cleaned.get("departure_date")
    if raw_date:
        iso, error = normalize_date(str(raw_date))
        if not error and iso:
            iso, past_error = resolve_past_date(iso, user_text)
            if not past_error and iso:
                cleaned["departure_date"] = iso
    return cleaned


def _execute_tool(
    name: str,
    arguments: str,
    tools_used: list[str] | None,
    user_text: str = "",
) -> str:
    from .tools import tools as agent_tools

    tool_map = {tool.name: tool for tool in agent_tools}
    if tools_used is not None and name not in tools_used:
        tools_used.append(name)
    try:
        args = json.loads(arguments or "{}")
        if not isinstance(args, dict):
            args = {}
    except ValueError:
        args = {}

    if name == "search_flights":
        args = _normalize_search_args(args, user_text)

    tool = tool_map.get(name)
    if tool is None:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        result = tool.invoke(args)
    except Exception as error:  # noqa: BLE001
        return json.dumps({"error": str(error)})
    if not isinstance(result, str):
        try:
            result = json.dumps(result, default=str)
        except Exception:
            result = str(result)
    return result[:MAX_TOOL_RESULT_CHARS]


def stream_groq(
    messages: list[dict[str, str]],
    system_prompt: str,
    timeout: float = 30.0,
    tools_used: list[str] | None = None,
) -> Iterator[str]:
    """Yield text tokens from Groq as they arrive. Runs tool calls when needed."""
    if not groq_available():
        raise RuntimeError("GROQ_API key is missing from .env")

    tool_defs = _tool_defs()
    conversation: list[dict[str, Any]] = list(messages)
    user_text = ""
    for item in reversed(messages):
        if item.get("role") == "user":
            user_text = str(item.get("content") or "")
            break

    for _round in range(MAX_TOOL_ROUNDS):
        payload: dict[str, Any] = {
            "model": _model(),
            "stream": True,
            "temperature": 0,
            "messages": _messages(conversation, system_prompt),
        }
        if tool_defs:
            payload["tools"] = tool_defs
            payload["tool_choice"] = "auto"

        assistant_text: list[str] = []
        pending_calls: dict[int, dict[str, str]] = {}

        with httpx.Client(timeout=timeout) as client:
            with client.stream(
                "POST", GROQ_URL, headers=_headers(), json=payload
            ) as response:
                if response.status_code >= 400:
                    body = response.read().decode("utf-8", "replace")[:300]
                    raise RuntimeError(f"Groq API error {response.status_code}: {body}")
                for line in response.iter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except ValueError:
                        continue
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    content = delta.get("content")
                    if content:
                        assistant_text.append(content)
                        yield content
                    for call_delta in delta.get("tool_calls") or []:
                        index = int(call_delta.get("index") or 0)
                        entry = pending_calls.setdefault(
                            index, {"id": "", "name": "", "arguments": ""}
                        )
                        if call_delta.get("id"):
                            entry["id"] = str(call_delta["id"])
                        function = call_delta.get("function") or {}
                        if function.get("name"):
                            entry["name"] = str(function["name"])
                        if function.get("arguments"):
                            entry["arguments"] += str(function["arguments"])

        if not pending_calls:
            return

        calls = [pending_calls[i] for i in sorted(pending_calls)]
        normalized_calls = []
        for index, call in enumerate(calls):
            normalized_calls.append(
                {
                    "id": call["id"] or f"call_{index}",
                    "type": "function",
                    "function": {
                        "name": call["name"],
                        "arguments": call["arguments"] or "{}",
                    },
                }
            )
        conversation.append(
            {
                "role": "assistant",
                "content": "".join(assistant_text) or None,
                "tool_calls": normalized_calls,
            }
        )
        for call in normalized_calls:
            name = call["function"]["name"]
            result = _execute_tool(
                name, call["function"]["arguments"], tools_used, user_text
            )
            conversation.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "name": name,
                    "content": result,
                }
            )


def complete_groq(
    messages: list[dict[str, str]],
    system_prompt: str,
    timeout: float = 20.0,
    tools_used: list[str] | None = None,
) -> str:
    """Return a full Groq reply (non-streaming), including tool use."""
    return "".join(
        stream_groq(messages, system_prompt, timeout=timeout, tools_used=tools_used)
    )
