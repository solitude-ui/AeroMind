#import /backend path
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))


from app.agent.state import ConversationState, add_message

state: ConversationState = {
    "messages": [],
    "current_intent": None,
    "flight_details": {},
    "tool_results": {},
    "pending_tool": None,
    "booking_status": None,
    "error": None
}

# Add user message
state = add_message(
    state,
    "user",
    "Find flights from Delhi to Mumbai"
)

# Add assistant message
state = add_message(
    state,
    "assistant",
    "Sure! What date would you like to travel?"
)

print(state)