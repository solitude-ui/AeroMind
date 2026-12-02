
#LangGraph allows us to create a workflow using:
# - Nodes: Individual operations.
# - Edges: Connections between operations.
# - Conditional edges: Connections that depend on a decision.
# - State: Shared information between nodes.

#we are building this graph
# START
#   |
#   v
# classify_intent
#   |
#   |------ Normal answer ------> END
#   |
#   |------ Tool request -------> tool_executor
#                                       |
#                                       v
#                                      END

from typing import Literal

from langgraph.graph import StateGraph, START, END

from .state import ConversationState
from .gemini_client import (
    call_gemini,
    get_gemini_tool_schema
)


# ==================================
# 1. DEFINE AVAILABLE TOOL SCHEMAS
# ==================================

#We are telling Gemini which functions it can request.
tool_schemas = [

    get_gemini_tool_schema(
        "retrieve_travel_information",
        "Retrieve travel policies and information using RAG.",
        {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "filters": {
                    "type": "object",
                    "additionalProperties": {"type": "string"}
                }
            },
            "required": ["query"]
        }
    ),

    get_gemini_tool_schema(
        "search_flights",
        "Find flight schedules using AviationStack. "
        "This does not guarantee fares or bookable seats.",
        {
            "type": "object",
            "properties": {
                "origin": {"type": "string"},
                "destination": {"type": "string"},
                "departure_date": {"type": "string"},
                "passengers": {"type": "integer"}
            },
            "required": [
                "origin",
                "destination",
                "departure_date"
            ]
        }
    ),

    get_gemini_tool_schema(
        "get_flight_status",
        "Retrieve the current status of a flight.",
        {
            "type": "object",
            "properties": {
                "flight_number": {"type": "string"},
                "flight_date": {"type": "string"}
            },
            "required": ["flight_number"]
        }
    ),

    get_gemini_tool_schema(
        "predict_delay",
        "Predict possible flight delays.",
        {
            "type": "object",
            "properties": {
                "flight_number": {"type": "string"},
                "departure_date": {"type": "string"},
                "origin": {"type": "string"},
                "destination": {"type": "string"}
            },
            "required": ["flight_number", "departure_date"]
        }
    )
]


# ==================================
# 2. INTENT CLASSIFICATION NODE
# ==================================

#This is our first agent node.It sends the user's conversation to Gemini.
def classify_intent(state: ConversationState):

    messages = state["messages"]

    response = call_gemini(
        messages,
        functions=tool_schemas
    )

    # Gemini requested a tool
    if response["type"] == "tool_call":

        tool_name = response["name"]

        intent_map = {
            "retrieve_travel_information": "travel_information",
            "search_flights": "flight_search",
            "get_flight_status": "flight_status",
            "predict_delay": "delay_prediction"
        }

        return {
            "current_intent": intent_map.get(
                tool_name, "unknown"
            ),
            "pending_tool": tool_name,
            "tool_call": {
                "name": tool_name,
                "args": response["args"]
            }
        }

    # Gemini returned a normal text answer
    return {
        "current_intent": "general",
        "tool_call": None,
        "pending_tool": None,
        "messages": messages + [{
            "role": "assistant",
            "content": response["content"],
            "tool_name": None,
            "tool_args": None
        }]
    }


# ==================================
# 3. TOOL REQUEST NODE
# ==================================

def tool_requested(state: ConversationState):

    tool_call = state["tool_call"]

    return {
        "messages": state["messages"] + [{
            "role": "assistant",
            "content": (
                f"Tool requested: {tool_call['name']}. "
                "The request has been routed successfully. "
                "Tool execution will be connected next."
            ),
            "tool_name": tool_call["name"],
            "tool_args": tool_call["args"]
        }]
    }


# ==================================
# 4. ROUTING FUNCTION
# ==================================

#This is the decision-maker for the LangGraph workflow.
def route_after_classification(
    state: ConversationState
) -> Literal["tool_requested", "__end__"]:

    if state.get("tool_call"):
        return "tool_requested"

    return END


# ==================================
# 5. BUILD LANGGRAPH
# ==================================


#This connects everything.

# START means the beginning of the workflow.

# END means the workflow has finished.

# add_conditional_edges() allows the graph to choose its next node based on the state

def build_graph():

    workflow = StateGraph(ConversationState)

    workflow.add_node(
        "classify_intent",
        classify_intent
    )

    workflow.add_node(
        "tool_requested",
        tool_requested
    )

    workflow.add_edge(
        START,
        "classify_intent"
    )

    workflow.add_conditional_edges(
        "classify_intent",
        route_after_classification,
        {
            "tool_requested": "tool_requested",
            END: END
        }
    )

    workflow.add_edge(
        "tool_requested",
        END
    )

    return workflow.compile()


# Compiled graph
agent_graph = build_graph()
