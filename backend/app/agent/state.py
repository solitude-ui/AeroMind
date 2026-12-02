#for an agentic ai.
#state-->A state is simply the current condition or progress of your agent while completing a task.
#TypeDict--->In agent frameworks like LangGraph, TypedDict defines the schema of an agent's shared state as a typed dictionary with fixed keys and value types.

from typing import TypedDict,List,Dict,Any,Optional


class Message(TypedDict):
    role: str
    content: str
    tool_name: Optional[str]
    tool_args: Optional[Dict[str, Any]]

# message = {
#     "role": "user",
#     "content": "Find flights from Delhi to Mumbai",
#     "tool_name": None,
#     "tool_args": None
# }

#TypeDict for Flight Details
class FlightDetails(TypedDict,total=False):
    origin: str
    destination: str
    departure_date: str
    passengers: int
    return_date: Optional[str]
    travel_class: Optional[str]


class ToolCall(TypedDict):
    name: str
    args: Dict[str, Any]

#typeDict for Conversation Details
##Main LangGraph state
class ConversationState(TypedDict):
    messages: List[Message] #-->stores conv history
    current_intent: Optional[str]#--->Search, booking, status, etc.
    flight_details: FlightDetails#--->	Stores user flight requirements
    tool_results: Dict[str, Any]#--->Stores responses from external tools
    pending_tool: Optional[str]#---->	Tool waiting to be executed
    booking_status: Optional[str]#--->Current booking progress
    error: Optional[str]#--->Stores errors if something fails
    tool_call: Optional[ToolCall]#-->enable tool call

# 4. Helper function
def add_message(
    state: ConversationState,
    role: str,
    content: str,
    tool_name: Optional[str] = None,
    tool_args: Optional[Dict[str, Any]] = None
) -> ConversationState:

    new_message: Message = {
        "role": role,
        "content": content,
        "tool_name": tool_name,
        "tool_args": tool_args
    }

    return {
        **state,
        "messages": state["messages"] + [new_message]
    }