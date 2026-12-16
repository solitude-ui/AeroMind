import asyncio
import json
import os
from typing import Any

from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage
from starlette.concurrency import run_in_threadpool

from app.agent.graph import agent_graph
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter()

# Reply with the offline fallback when the agent is slower than this limit.
CHAT_TIMEOUT_SECONDS = float(os.getenv("CHAT_TIMEOUT_SECONDS", "20"))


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


def _fallback_reply(request: ChatRequest) -> ChatResponse:
    """Answer without the LLM when the agent is delayed or fails."""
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


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Handle a user chat message and return the agent's reply."""
    if not request.session_id.strip():
        raise HTTPException(status_code=400, detail="session_id cannot be empty.")
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="message cannot be empty.")

    config = {"configurable": {"thread_id": request.session_id}}
    payload = {"messages": [HumanMessage(content=request.message)]}

    try:
        result = await asyncio.wait_for(
            run_in_threadpool(agent_graph.invoke, payload, config),
            timeout=CHAT_TIMEOUT_SECONDS,
        )
    except Exception as error:
        print(f"Chat agent fallback used: {error}")
        return _fallback_reply(request)

    messages = result.get("messages", []) if isinstance(result, dict) else []
    if not messages:
        return _fallback_reply(request)

    reply = _message_text(messages[-1].content)
    tools_used, sources = _collect_metadata(messages)

    return ChatResponse(
        session_id=request.session_id,
        reply=reply,
        status="success",
        sources=sources,
        tools_used=tools_used,
    )
