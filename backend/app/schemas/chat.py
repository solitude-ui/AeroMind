from typing import Any, Optional

# Pydantic imports
from pydantic import BaseModel, Field

# RAG base schema
from .base import BaseSchema


# ==========================================
# RAG MODULE SCHEMAS (Member 1)
# ==========================================

# Request received by RAG module
class ChatQuery(BaseSchema):
    question: str = Field(..., min_length=1)


# Response returned by RAG module
# Renamed to avoid conflict with Agentic AI ChatResponse
class RAGChatResponse(BaseSchema):
    answer: str
    sources: list[str] = Field(default_factory=list)


# ==========================================
# AGENTIC AI CHAT SCHEMAS (Member 2)
# ==========================================

# Request received from frontend
class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1)
    context: Optional[dict[str, Any]] = None


# Response returned to frontend
class ChatResponse(BaseModel):
    session_id: str
    reply: str
    status: str = "success"
    sources: list[dict[str, Any]] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
