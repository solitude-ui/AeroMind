
# ==========================================
# HOW THIS LANGGRAPH WORKFLOW WORKS
# ==========================================

# LangGraph allows us to create an AI workflow using:
#
# - Nodes: Individual operations performed by the agent.
# - Edges: Connections between different nodes.
# - Conditional edges: Decide which node should execute next.
# - State: Shared information passed between nodes.
#
# We are building the following graph:
#
#                 START
#                   |
#                   v
#                 agent
#                   |
#                   |
#          Does Gemini request a tool?
#                   |
#             Conditional Edge
#                /      \
#               /        \
#          Tool Call    Normal Answer
#              |             |
#              v             v
#            tools          END
#              |
#              |
#              v
#             agent
#              |
#              v
#             END
#
# Explanation:
# 1. The agent receives the user's message.
# 2. Gemini analyses the request.
# 3. If a tool is needed, the workflow routes to ToolNode.
# 4. ToolNode executes the requested tool.
# 5. The tool result is passed back to Gemini.
# 6. Gemini generates a final response using the tool result.
# 7. If no tool is needed, the workflow directly ends.


#check gemini api load
import os
from pathlib import Path
from dotenv import load_dotenv

## Locate project root
PROJECT_ROOT = Path(__file__).resolve().parents[3]

## Locate .env
ENV_PATH = PROJECT_ROOT / "backend" / "app" / "api" / ".env"

## Load environment variables
load_dotenv(ENV_PATH)

## Get API key
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY missing from .env")

from typing import Literal

# ChatGoogleGenerativeAI connects our application to Google's Gemini model.
from langchain_google_genai import ChatGoogleGenerativeAI

# SystemMessage allows us to provide instructions to Gemini.
from langchain_core.messages import SystemMessage

# StateGraph is used to construct our workflow.
# START represents the beginning of the workflow.
# END represents the completion of the workflow.
from langgraph.graph import StateGraph, START, END

# ToolNode automatically executes tools requested by the LLM.
# tools_condition checks whether the LLM response contains a tool call.
from langgraph.prebuilt import ToolNode, tools_condition

# MemorySaver stores conversation checkpoints in memory.
from langgraph.checkpoint.memory import MemorySaver

# Import our shared conversation state.
from .state import ConversationState

# Import the tools available to our AI agent.
from .tools import tools


# ==========================================
# 1. INITIALIZE GEMINI
# ==========================================

# We initialize Google's Gemini model.
#
# model:
# Specifies which Gemini model we want to use.
#
# temperature:
# Controls the randomness of the model.
# 0 means more consistent and predictable responses.

llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash",
    temperature=0
)


# Bind our available tools to Gemini.
#
# This tells Gemini which tools it can request.
# Gemini does NOT execute these tools directly.
# It only decides when a tool is needed and generates
# the corresponding tool call with arguments.
#
# The actual execution happens inside ToolNode.

llm_with_tools = llm.bind_tools(tools)


# ==========================================
# 2. SYSTEM PROMPT
# ==========================================

# System prompt defines the behaviour and responsibilities
# of our AeroMind AI assistant.
#
# It provides instructions that guide Gemini's responses.
#
# These instructions help prevent the model from:
# - Inventing flight information.
# - Giving unsupported travel policies.
# - Claiming a booking is confirmed without verification.
#
# It also tells Gemini when to request additional
# information from the user.

SYSTEM_PROMPT = """
You are AeroMind, an intelligent flight assistant.

Your responsibilities:
1. Understand the user's travel request.
2. Use available tools when external information is required.
3. You may request multiple tools when necessary.
4. Never invent flight details or travel policies.
5. Use tool results as evidence for your answers.
6. If required information is missing, ask the user.
7. Never claim that a booking is confirmed unless
   an actual booking service confirms it.
MULTI-TOOL REASONING RULES:

1. Identify every requirement in the user's request.

2. Use search_flights for flight search requests.

3. Use retrieve_travel_information for airline
   and airport policy questions.

4. Use predict_delay when the user requests
   flight delay information.

5. Execute all relevant tools before generating
   the final combined answer.

6. Use actual tool results when answering.
   Never invent missing flight or policy details.

7. If one tool fails, report the failure clearly
   and still provide other successful results.

8. Do not claim a booking is completed unless
   the booking service confirms it.
"""


# ==========================================
# 3. AGENT NODE
# ==========================================

# This is the main AI node of our LangGraph workflow.
#
# Its responsibility is to:
# 1. Receive the current conversation state.
# 2. Extract conversation messages.
# 3. Send the messages and system instructions to Gemini.
# 4. Receive Gemini's response.
#
# Gemini can return either:
# - A normal text response.
# - A tool call requesting external information.
#
# The response is added to the shared state.

def agent_node(state: ConversationState):

    # Extract all previous conversation messages.
    # This maintains the conversation context.
    messages = state["messages"]

    # Send the system prompt and conversation history to Gemini.
    #
    # llm_with_tools is used instead of the normal LLM
    # because we want Gemini to have access to our tools.
    #
    # invoke() sends the request and waits for the response.

    response = llm_with_tools.invoke(
        [
            SystemMessage(content=SYSTEM_PROMPT),
            *messages
        ]
    )

    # Return the response to LangGraph.
    #
    # "messages": [response]
    # Adds Gemini's response to the messages state.
    #
    # "error": None
    # Clears any previous error.
    #
    # Note: The actual state update behaviour depends
    # on the reducers defined in ConversationState.

    return {
        "messages": [response],
        "error": None
    }


# ==========================================
# 4. TOOL EXECUTION NODE
# ==========================================

# ToolNode is a prebuilt LangGraph component.
#
# It automatically:
# 1. Reads tool calls from the latest AIMessage.
# 2. Identifies the requested tool.
# 3. Extracts the tool arguments.
# 4. Executes the corresponding Python function.
# 5. Adds the tool result as a ToolMessage.
#
# We pass our imported tools list to ToolNode.
#
# This means we don't need to manually write
# an if-else condition for every individual tool.

tool_node = ToolNode(tools)


# ==========================================
# 5. BUILD WORKFLOW
# ==========================================

# This function creates and compiles our LangGraph workflow.
#
# StateGraph defines a graph that uses ConversationState
# as its shared state structure.

def build_graph():

    # Create a new workflow using our conversation state.
    workflow = StateGraph(ConversationState)

    # Register our nodes in the workflow.
    #
    # "agent" -> Handles Gemini communication.
    # "tools" -> Executes the requested Python tools.

    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tool_node)

    # Define the starting point of the workflow.
    #
    # Every new graph execution starts from the agent node.

    workflow.add_edge(START, "agent")

    # Add conditional routing after the agent node.
    #
    # tools_condition examines the latest AI response.
    #
    # If Gemini requests a tool:
    #     Route to "tools".
    #
    # If Gemini returns a normal answer:
    #     Route to END.
    #
    # The mapping connects the routing decisions
    # to their corresponding graph nodes.

    workflow.add_conditional_edges(
        "agent",
        tools_condition,
        {
            "tools": "tools",
            END: END
        }
    )

    # After executing a tool, return to the agent.
    #
    # Why?
    # Because the tool result alone is not necessarily
    # the final answer.
    #
    # Gemini needs to analyse the tool result and generate
    # a human-readable response.
    #
    # If Gemini requests another tool, the workflow
    # can execute it again.
    #
    # If Gemini has enough information, it returns
    # a normal response and the workflow ends.

    workflow.add_edge("tools", "agent")

    # ==========================================
    # 6. ADD CONVERSATION MEMORY
    # ==========================================

    # MemorySaver stores graph checkpoints in memory.
    #
    # It allows the graph to preserve conversation state
    # between executions when the same thread_id is used.
    #
    # Important:
    # MemorySaver is in-memory storage.
    # Data may be lost when the application restarts.
    #
    # For permanent storage, we can later use
    # SQLite or PostgreSQL checkpointing.

    memory = MemorySaver()

    # Compile the workflow into an executable graph.
    #
    # checkpointer enables conversation checkpointing.
    #
    # The returned graph can now be invoked
    # with user messages and a thread_id.

    return workflow.compile(
        checkpointer=memory
    )


# ==========================================
# 7. COMPILE AND CREATE AGENT GRAPH
# ==========================================

# Build the workflow and store the compiled graph.
#
# Other parts of our application can import agent_graph
# and invoke it to process user requests.

agent_graph = build_graph()
