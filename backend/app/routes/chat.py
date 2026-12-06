#chat API route
    ##-->This assumes your existing graph uses MessagesState, has a checkpointer,
    # and returns the assistant's final message last.We'll verify those assumptions against your actual code.

from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage

from app.agent.graph import agent_graph
from app.schemas.chat import ChatRequest, ChatResponse

# Create a router to group chat-related API endpoints
router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """Handle a user chat message and return the agent's reply."""

    # 1. Check that session_id and message are not blank
    if not request.session_id.strip():
        raise HTTPException(status_code=400, detail="session_id cannot be empty.")

    if not request.message.strip():
        raise HTTPException(status_code=400, detail="message cannot be empty.")

    try:
        # 2. Use session_id as thread_id so LangGraph remembers past messages
        config = {
            "configurable": {
                "thread_id": request.session_id
            }
        }

        # 3. Send the user's message to the LangGraph agent
        result = agent_graph.invoke(
            {
                "messages": [
                    HumanMessage(content=request.message)
                ]
            },
            config=config,
        )

        # 4. Get the last message from the conversation (the assistant's reply)
        messages = result.get("messages", [])
        if not messages:
            raise HTTPException(status_code=500, detail="Agent returned no messages.")

        reply = messages[-1].content

        # 5. If the reply is a list of content blocks, join all text parts into one string
        if isinstance(reply, list):
            reply = " ".join(
                block["text"]
                for block in reply
                if isinstance(block, dict) and "text" in block
            )

        # 6. Return the formatted response to the client
        return ChatResponse(
            session_id=request.session_id,
            reply=reply,
            status="success",
        )

    except HTTPException:
        # Keep intentional HTTP errors (like 400 or 500 above) unchanged
        raise

    except Exception as error:
        # Catch any unexpected error and return a clean 500 API error
        raise HTTPException(
            status_code=500,
            detail=f"Agent processing failed: {error}",
        )