from pydantic import Field
from .base import BaseSchema


class ChatQuery(BaseSchema):
    question: str = Field(..., min_length=1)


class ChatResponse(BaseSchema):
    answer: str
    sources: list[str] = Field(default_factory=list)