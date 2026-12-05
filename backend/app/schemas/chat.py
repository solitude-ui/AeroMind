
#chat request and response schemas
        # -->This ensures the frontend and backend follow a consistent communication format.
#ensure---pip install fastapi uvicorn httpx pydantic


from pydantic import BaseModel, Field


# Request received from frontend
class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1)


# Response returned to frontend
class ChatResponse(BaseModel):
    session_id: str
    reply: str
    status: str