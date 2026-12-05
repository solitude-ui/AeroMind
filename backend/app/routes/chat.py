#chat API route
    ##-->This assumes your existing graph uses MessagesState, has a checkpointer,
    # and returns the assistant's final message last.We'll verify those assumptions against your actual code.

from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage

from app.schemas.chat import ChatRequest, ChatResponse
from app.agent.graph import agent_graph


router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):

    try:
        # Same session ID maintains the same conversation
        config = {
            "configurable": {
                "thread_id": request.session_id
            }
        }

        # Send user message to LangGraph
        result = agent_graph.invoke(
            {
                "messages": [
                    HumanMessage(content=request.message)
                ]
            },
            config=config
        )

        # Get the final assistant response
        last_message = result["messages"][-1]
        reply = last_message.content
        # Convert structured content into a readable string if necessary
        if isinstance(reply, list):
            reply = " ".join(
                block["text"]
                for block in reply
                if isinstance(block, dict) and "text" in block
            )

        return ChatResponse(
            session_id=request.session_id,
            reply=reply,
            status="success"
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Agent processing failed: {str(e)}"
        )