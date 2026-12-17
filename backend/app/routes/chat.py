import asyncio
import json
import os
import threading
from typing import Any, AsyncIterator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage
from starlette.concurrency import run_in_threadpool

from ..agent.graph import agent_graph, build_system_prompt
from ..agent.groq_client import complete_groq, groq_available, stream_groq
from ..agent.memory_store import append_turn, load_history
from ..schemas.chat import ChatRequest, ChatResponse

router = APIRouter()

# Reply with the offline fallback when the agent is slower than this limit.
CHAT_TIMEOUT_SECONDS = float(os.getenv("CHAT_TIMEOUT_SECONDS", "20"))
# Switch to Groq when Gemini does not send its first token within this limit.
GEMINI_TIMEOUT_SECONDS = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "20"))
GROQ_TIMEOUT_SECONDS = float(os.getenv("GROQ_TIMEOUT_SECONDS", "30"))

GROQ_PROMPT_SUFFIX = (
    "\nYou are now answering through the Groq fallback model. "
    "Use the conversation history above to keep full context. "
    "You have the same tools as the main model. Call them before answering "
    "questions about flight status, delays, flights, prices, or policies. "
    "Do not invent flight data or policies. Answer only what the user asked.\n"
)


def _groq_system_prompt() -> str:
    return build_system_prompt() + GROQ_PROMPT_SUFFIX


def _message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and "text" in block
        )
    return str(content or "")


def _as_dict(content: Any) -> Any:
    if isinstance(content, dict):
        return content
    if isinstance(content, str):
        try:
            return json.loads(content)
        except ValueError:
            return None
    return None


def _collect_metadata(messages: list[Any]) -> tuple[list[str], list[dict[str, Any]]]:
    """Read tool names and RAG source entries from tool messages."""
    tools_used: list[str] = []
    sources: list[dict[str, Any]] = []

    for message in messages:
        if getattr(message, "type", None) != "tool":
            continue
        name = getattr(message, "name", None)
        if name and name not in tools_used:
            tools_used.append(name)
        data = _as_dict(getattr(message, "content", None))
        if not isinstance(data, dict):
            continue
        items = data.get("sources") or data.get("results")
        if isinstance(items, dict):
            items = items.get("sources") or items.get("results") or [items]
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, dict) and ("title" in item or "snippet" in item):
                sources.append(
                    {
                        "id": str(item.get("id") or f"src-{len(sources) + 1}"),
                        "title": str(item.get("title") or "Travel policy source"),
                        "section": str(item.get("section") or ""),
                        "score": float(item.get("score") or 0),
                        "snippet": str(item.get("snippet") or ""),
                    }
                )

    return tools_used, sources


_CONTEXT_LABELS = (
    ("airline", "Airline"),
    ("flight_number", "Flight number"),
    ("flight_id", "Flight ID"),
    ("route", "Route"),
    ("origin_city", "Origin city"),
    ("destination_city", "Destination city"),
    ("departure_date", "Departure date"),
    ("departure_time", "Departure time"),
    ("arrival_time", "Arrival time"),
    ("cabin", "Cabin"),
    ("price", "Price"),
    ("currency", "Currency"),
    ("stops", "Stops"),
    ("delay_risk", "Historical delay risk estimate"),
    ("refund_policy", "Fare refund rule"),
    ("carry_on", "Carry-on baggage"),
    ("checked_bag", "Checked baggage"),
)


def _context_block(context: dict[str, Any] | None) -> str:
    """Build a text block from the flight selected in the frontend UI."""
    if not context:
        return ""
    lines = []
    for key, label in _CONTEXT_LABELS:
        value = context.get(key)
        if value in (None, ""):
            continue
        lines.append(f"- {label}: {value}")
    if not lines:
        return ""
    return (
        "SELECTED FLIGHT CONTEXT (from the app UI; this is the flight the user is viewing):\n"
        + "\n".join(lines)
        + "\nUse these details when the user says 'this flight' or asks about the selected flight. "
        "For delay risk questions, call predict_delay with the airline, origin IATA code, "
        "destination IATA code and departure date-time. For baggage, refund and cancellation "
        "policy questions, call retrieve_travel_information."
    )


def _with_context(message: str, context: dict[str, Any] | None) -> str:
    block = _context_block(context)
    if not block:
        return message
    return f"{block}\n\nUser message: {message}"


def _graph_config(session_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": session_id}}


def _existing_graph_messages(session_id: str) -> list[Any]:
    try:
        snapshot = agent_graph.get_state(_graph_config(session_id))
        values = snapshot.values if snapshot else None
        if isinstance(values, dict):
            return list(values.get("messages") or [])
    except Exception:
        pass
    return []


def _build_payload(request: ChatRequest) -> dict[str, Any]:
    """Seed the graph with stored memory when the checkpointer has no state."""
    messages: list[Any] = []
    if not _existing_graph_messages(request.session_id):
        for item in load_history(request.session_id):
            if item["role"] == "user":
                messages.append(HumanMessage(content=item["content"]))
            else:
                messages.append(AIMessage(content=item["content"]))
    messages.append(
        HumanMessage(content=_with_context(request.message, request.context))
    )
    return {"messages": messages}


def _groq_history(request: ChatRequest) -> list[dict[str, str]]:
    history = load_history(request.session_id)
    history.append(
        {"role": "user", "content": _with_context(request.message, request.context)}
    )
    return history


def _fallback_reply(request: ChatRequest) -> ChatResponse:
    """Answer without any LLM when both Gemini and Groq fail."""
    text = request.message.lower()
    context = request.context or {}
    route = context.get("route")
    flight_label = (
        f"{context.get('flight_number', 'selected flight')} ({route})"
        if route
        else "the current travel context"
    )

    if any(word in text for word in ("baggage", "luggage", "carry")):
        body = (
            f"**Baggage allowance** for {flight_label}: economy fares normally include "
            "1 cabin bag (8 kg) and 1 checked bag (23 kg). Business fares include "
            "2 × 32 kg checked bags. Check the fare rules before travel."
        )
    elif any(word in text for word in ("delay", "risk", "on-time")):
        body = (
            f"**Delay risk** for {flight_label}: historical estimates are low for "
            "morning departures. This is not live flight data."
        )
    elif any(word in text for word in ("refund", "cancel", "policy")):
        body = (
            f"**Refund and change policy** for {flight_label}: most fares allow "
            "changes before departure. US-origin bookings can be cancelled within "
            "24 hours for a full refund when booked 7 or more days before departure."
        )
    else:
        body = (
            f"**AeroMind AI** is busy right now. For {flight_label}, ask about "
            "baggage, delay risk, or refund rules and I will answer from "
            "offline guidance."
        )

    return ChatResponse(
        session_id=request.session_id,
        reply=body,
        status="fallback",
    )


def _sse(data: dict[str, Any]) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _gemini_token_stream(request: ChatRequest) -> AsyncIterator[tuple[str, Any]]:
    """Run the LangGraph agent in a thread and yield ('token'|'error'|'done', value)."""
    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()
    loop = asyncio.get_running_loop()
    stop = threading.Event()
    payload = _build_payload(request)
    config = _graph_config(request.session_id)

    def worker() -> None:
        try:
            for chunk, metadata in agent_graph.stream(
                payload, config, stream_mode="messages"
            ):
                if stop.is_set():
                    return
                if (metadata or {}).get("langgraph_node") != "agent":
                    continue
                text = _message_text(getattr(chunk, "content", ""))
                if text:
                    loop.call_soon_threadsafe(queue.put_nowait, ("token", text))
            loop.call_soon_threadsafe(queue.put_nowait, ("done", None))
        except Exception as error:  # noqa: BLE001
            loop.call_soon_threadsafe(queue.put_nowait, ("error", str(error)))

    threading.Thread(target=worker, daemon=True).start()

    first = True
    while True:
        try:
            if first:
                kind, data = await asyncio.wait_for(
                    queue.get(), timeout=GEMINI_TIMEOUT_SECONDS
                )
            else:
                kind, data = await asyncio.wait_for(
                    queue.get(), timeout=CHAT_TIMEOUT_SECONDS
                )
        except asyncio.TimeoutError:
            stop.set()
            yield ("error", "Gemini timeout")
            return
        first = False
        if kind == "token":
            yield (kind, data)
        else:
            yield (kind, data)
            return


async def _groq_token_stream(
    request: ChatRequest, tools_used: list[str] | None = None
) -> AsyncIterator[tuple[str, Any]]:
    """Stream Groq tokens from a thread; yields ('token'|'error'|'done', value)."""
    if not groq_available():
        yield ("error", "GROQ_API key is missing")
        return

    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()
    loop = asyncio.get_running_loop()
    messages = _groq_history(request)

    def worker() -> None:
        try:
            for text in stream_groq(
                messages,
                _groq_system_prompt(),
                timeout=GROQ_TIMEOUT_SECONDS,
                tools_used=tools_used,
            ):
                if text:
                    loop.call_soon_threadsafe(queue.put_nowait, ("token", text))
            loop.call_soon_threadsafe(queue.put_nowait, ("done", None))
        except Exception as error:  # noqa: BLE001
            loop.call_soon_threadsafe(queue.put_nowait, ("error", str(error)))

    threading.Thread(target=worker, daemon=True).start()

    first = True
    while True:
        try:
            if first:
                kind, data = await asyncio.wait_for(
                    queue.get(), timeout=GROQ_TIMEOUT_SECONDS
                )
            else:
                kind, data = await asyncio.wait_for(
                    queue.get(), timeout=GROQ_TIMEOUT_SECONDS
                )
        except asyncio.TimeoutError:
            yield ("error", "Groq timeout")
            return
        first = False
        yield (kind, data)
        if kind in ("done", "error"):
            return


async def _event_stream(request: ChatRequest) -> AsyncIterator[str]:
    reply_parts: list[str] = []
    provider = "gemini"
    status = "success"
    tools_used: list[str] = []
    sources: list[dict[str, Any]] = []

    try:
        async for kind, data in _gemini_token_stream(request):
            if kind == "token":
                reply_parts.append(data)
                yield _sse({"type": "token", "text": data})
            elif kind == "error":
                print(f"Gemini stream failed, switching to Groq: {data}")
                provider = "groq"
                break
    except Exception as error:  # noqa: BLE001
        print(f"Gemini stream error, switching to Groq: {error}")
        provider = "groq"

    if provider == "gemini" and not "".join(reply_parts).strip():
        # The graph may have answered without LLM tokens (e.g. validation replies).
        messages = _existing_graph_messages(request.session_id)
        if messages:
            final_text = _message_text(getattr(messages[-1], "content", ""))
            if final_text and getattr(messages[-1], "type", None) != "human":
                reply_parts.append(final_text)
                yield _sse({"type": "token", "text": final_text})
        if not "".join(reply_parts).strip():
            provider = "groq"

    if provider == "gemini":
        tools_used, sources = _collect_metadata(_existing_graph_messages(request.session_id))
    else:
        # Gemini failed before sending a reply: use Groq with full stored history.
        groq_tools: list[str] = []
        yielded_any = bool("".join(reply_parts).strip())
        if not yielded_any:
            reply_parts.clear()
            status = "fallback"
            async for kind, data in _groq_token_stream(request, groq_tools):
                if kind == "token":
                    reply_parts.append(data)
                    yield _sse({"type": "token", "text": data})
                elif kind == "error":
                    print(f"Groq fallback failed: {data}")
                    provider = "offline"
                    break
        else:
            # Gemini was cut off mid-reply: finish the answer with Groq.
            status = "fallback"
            provider = "groq"
            continuation_request = request.model_copy(
                update={
                    "message": (
                        request.message
                        + "\n\nPartial answer already shown to the user:\n"
                        + "".join(reply_parts)
                        + "\nContinue the answer from this point without repeating it."
                    )
                }
            )
            async for kind, data in _groq_token_stream(continuation_request, groq_tools):
                if kind == "token":
                    reply_parts.append(data)
                    yield _sse({"type": "token", "text": data})
                elif kind == "error":
                    print(f"Groq continuation failed: {data}")
                    break
        tools_used = groq_tools

    if provider == "offline":
        # Both LLM providers failed: send one offline fallback text.
        fallback = _fallback_reply(request)
        reply_parts = [fallback.reply]
        yield _sse({"type": "token", "text": fallback.reply})
        status = "fallback"
        tools_used, sources = [], []

    reply = "".join(reply_parts).strip()
    if not reply:
        fallback = _fallback_reply(request)
        reply = fallback.reply
        yield _sse({"type": "token", "text": reply})
        status = "fallback"
        provider = "offline"

    append_turn(
        request.session_id,
        request.message,
        reply,
        provider=provider,
        tools_used=tools_used,
        sources=sources,
    )

    yield _sse(
        {
            "type": "done",
            "session_id": request.session_id,
            "reply": reply,
            "status": status,
            "provider": provider,
            "sources": sources,
            "tools_used": tools_used,
        }
    )


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest) -> StreamingResponse:
    """Stream chat reply tokens as server-sent events (Gemini, then Groq fallback)."""
    if not request.session_id.strip():
        raise HTTPException(status_code=400, detail="session_id cannot be empty.")
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="message cannot be empty.")

    return StreamingResponse(
        _event_stream(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Handle a user chat message and return the agent's reply (non-streaming)."""
    if not request.session_id.strip():
        raise HTTPException(status_code=400, detail="session_id cannot be empty.")
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="message cannot be empty.")

    config = _graph_config(request.session_id)
    payload = _build_payload(request)

    try:
        result = await asyncio.wait_for(
            run_in_threadpool(agent_graph.invoke, payload, config),
            timeout=CHAT_TIMEOUT_SECONDS,
        )
    except Exception as error:
        print(f"Chat agent failed, trying Groq: {error}")
        try:
            groq_tools: list[str] = []
            reply = await run_in_threadpool(
                complete_groq,
                _groq_history(request),
                _groq_system_prompt(),
                GROQ_TIMEOUT_SECONDS,
                groq_tools,
            )
            append_turn(
                request.session_id,
                request.message,
                reply,
                provider="groq",
                tools_used=groq_tools,
            )
            return ChatResponse(
                session_id=request.session_id,
                reply=reply,
                status="fallback",
            )
        except Exception as groq_error:  # noqa: BLE001
            print(f"Groq fallback failed: {groq_error}")
            fallback = _fallback_reply(request)
            append_turn(
                request.session_id, request.message, fallback.reply, provider="offline"
            )
            return fallback

    messages = result.get("messages", []) if isinstance(result, dict) else []
    if not messages:
        fallback = _fallback_reply(request)
        append_turn(
            request.session_id, request.message, fallback.reply, provider="offline"
        )
        return fallback

    reply = _message_text(messages[-1].content)
    tools_used, sources = _collect_metadata(messages)
    append_turn(
        request.session_id,
        request.message,
        reply,
        provider="gemini",
        tools_used=tools_used,
        sources=sources,
    )

    return ChatResponse(
        session_id=request.session_id,
        reply=reply,
        status="success",
        sources=sources,
        tools_used=tools_used,
    )
