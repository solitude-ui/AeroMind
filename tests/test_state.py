#import /backend path
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))




import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))


from app.agent.state import ConversationState
from langchain_core.messages import HumanMessage, AIMessage


# Initialize conversation state
state: ConversationState = {
    "messages": [],
    "current_intent": None,
    "flight_details": {},
    "tool_results": {},
    "pending_tool": None,
    "booking_status": None,
    "error": None,
    "tool_call": None
}


# Add user message
state["messages"].append(
    HumanMessage(content="Find flights from Delhi to Mumbai")
)


# Add assistant message
state["messages"].append(
    AIMessage(content="Sure! What date would you like to travel?")
)


print("\nConversation State:")
print(state)


# Check tool contracts
from app.agent.tool_contracts import (
    search_flights,
    predict_delay,
    book_flight
)


print("\nTool Contracts:")
print(search_flights.__annotations__)
print(predict_delay.__annotations__)
print(book_flight.__annotations__)

