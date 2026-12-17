from pydantic import Field
from .base import BaseSchema


class DocumentSchema(BaseSchema):
    filename: str
    file_type: str
    content: str | None = None
    metadata: dict = Field(default_factory=dict)