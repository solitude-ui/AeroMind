
# state --> A state is simply the current condition or progress of your
# agent while completing a task.

# TypedDict --> In agent frameworks like LangGraph, TypedDict defines
# the schema of an agent's shared state as a typed dictionary with
# fixed keys and value types.

from typing import TypedDict, Dict, Any, Optional
from langgraph.graph import MessagesState


# ---------------------------------------------------------
# 1. Message structure
# ---------------------------------------------------------

# Earlier, we created a custom Message TypedDict.
# Now we use LangGraph's MessagesState, which manages messages
# using LangChain message objects such as:
# HumanMessage, AIMessage and ToolMessage.
#
# This is required for LangGraph's ToolNode and tools_condition
# to work correctly.


# ---------------------------------------------------------
# 2. TypedDict for Flight Details
# ---------------------------------------------------------

class FlightDetails(TypedDict, total=False):
    origin: str
    destination: str
    departure_date: str
    passengers: int
    return_date: Optional[str]
    travel_class: Optional[str]


# ---------------------------------------------------------
# 3. TypedDict for Tool Call
# ---------------------------------------------------------

class ToolCall(TypedDict):
    name: str
    args: Dict[str, Any]


# ---------------------------------------------------------
# 4. Main LangGraph State
# ---------------------------------------------------------

# MessagesState already provides the messages field.
# It also manages message updates using an internal reducer.
#
# We extend it with our custom agent-related fields.

class ConversationState(MessagesState,total=False):
    current_intent: Optional[str]
    flight_details: FlightDetails
    tool_results: Dict[str, Any]
    pending_tool: Optional[str]
    booking_status: Optional[str]
    error: Optional[str]
    tool_call: Optional[ToolCall]


# ---------------------------------------------------------
# 5. Helper function to add a message
# ---------------------------------------------------------

# Messages are now LangChain message objects.
# LangGraph automatically combines new messages with
# the existing conversation history.

# Therefore, we no longer need the old add_message()
# function that manually appended dictionary messages.
