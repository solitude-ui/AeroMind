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

#Check the tool contracts
from app.agent.tool_contracts import (
    search_flights,
    predict_delay,
    book_flight
)

print(search_flights.__annotations__)
print(predict_delay.__annotations__)
print(book_flight.__annotations__)