
# To run:
# python -m pytest tests/test_memory.py -v -s

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))


# verify path present
if not (BACKEND_PATH / "app" / "__init__.py").exists():
    raise FileNotFoundError(
        "Cannot find backend/app/__init__.py – make sure the package exists."
    )


# ==========================================
# HOW THIS TEST WORKS
# ==========================================

# We are testing conversation memory in LangGraph.
#
# Gemini is mocked so that this test does not
# require an actual Gemini API request.
#
# However, the LangGraph workflow and its
# MemorySaver checkpointer remain real.
#
# The same thread_id is used for both messages.
# This allows LangGraph to identify that both messages
# belong to the same conversation.
#
# Expected workflow:
#
# First Message:
# "I want to find flights from Delhi to Mumbai."
#                   |
#                   v
#             AeroMind Agent
#                   |
#                   v
#          Stores conversation state
#
# Second Message:
# "I want to travel on December 15."
#                   |
#                   v
#             AeroMind Agent
#                   |
#                   v
#       Retrieves previous conversation
#                   |
#                   v
#       Understands the travel context
#                   |
#                   v
#             Generates response
#
# Finally, we verify that the previous messages
# are still available in the conversation history.


# Import HumanMessage to represent user messages
# in LangChain's message format.
from langchain_core.messages import HumanMessage, AIMessage

# Import our compiled LangGraph workflow.
from app.agent.graph import agent_graph

# Import graph module so we can replace its Gemini model.
import app.agent.graph as graph_module


# ==========================================
# 1. CREATE MOCK GEMINI MODEL
# ==========================================

# MockGemini acts as a fake Gemini model.
#
# Instead of sending requests to the actual Gemini API,
# it returns predefined assistant responses.
#
# We also store the messages received by Gemini.
# This helps us verify whether previous conversation
# messages are passed to the model.

class MockGemini:

    def __init__(self):
        self.calls = []

    def invoke(self, messages):

        # Store the messages received during each invocation.
        self.calls.append(messages)

        # Return a predefined assistant response.
        return AIMessage(
            content="I understand your Delhi to Mumbai travel request."
        )


# ==========================================
# 2. CONFIGURE CONVERSATION MEMORY
# ==========================================

# thread_id uniquely identifies a conversation.
#
# Same thread_id = Same conversation.
# Different thread_id = Different conversation.
#
# LangGraph uses this ID to retrieve the previous
# conversation checkpoint from MemorySaver.

config = {
    "configurable": {
        "thread_id": "aeromind_test_user_001"
    }
}


# ==========================================
# 3. TEST CONVERSATION MEMORY
# ==========================================

# Pytest executes this function because its name
# starts with "test_".
#
# Both graph invocations must be inside this function.
# This ensures pytest collects and runs the test.

def test_conversation_memory(monkeypatch):

    # ==========================================
    # 4. REPLACE REAL GEMINI WITH MOCK GEMINI
    # ==========================================

    # Create our mock Gemini model.
    mock_gemini = MockGemini()

    # Replace the real Gemini model used by the agent.
    #
    # This prevents actual API requests during testing.
    # The graph and MemorySaver are not mocked.

    monkeypatch.setattr(
        graph_module,
        "llm_with_tools",
        mock_gemini
    )


    # ==========================================
    # 5. FIRST USER MESSAGE
    # ==========================================

    # The user starts a new conversation.
    #
    # We provide the initial state containing:
    # - messages: User conversation history.
    # - current_intent: Currently identified intent.
    # - flight_details: Collected flight information.
    # - tool_results: Results returned by tools.
    # - pending_tool: Tool waiting for execution.
    # - booking_status: Current booking status.
    # - error: Stores errors if any occur.
    #
    # This initializes our conversation state.

    response1 = agent_graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="I want to find flights from Delhi to Mumbai."
                )
            ],
            "current_intent": None,
            "flight_details": {},
            "tool_results": {},
            "pending_tool": None,
            "booking_status": None,
            "error": None
        },
        config=config
    )

    # Print the latest response generated by our agent.
    #
    # [-1] selects the last message in the conversation.
    # .content extracts its actual text.

    print("\nFIRST RESPONSE:")
    print(response1["messages"][-1].content)


    # ==========================================
    # 6. SECOND USER MESSAGE
    # ==========================================

    # The user provides additional travel information.
    #
    # Notice that we use the SAME thread_id.
    #
    # We only pass the new message here.
    # We don't manually pass the previous conversation.
    #
    # LangGraph retrieves the previous checkpoint
    # and combines it with the new message.
    #
    # This allows the agent to access the earlier
    # Delhi-to-Mumbai travel request.

    response2 = agent_graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="I want to travel on December 15."
                )
            ]
        },
        config=config
    )

    # Print the latest response generated after
    # processing the second user message.

    print("\nSECOND RESPONSE:")
    print(response2["messages"][-1].content)


    # ==========================================
    # 7. VERIFY CONVERSATION MEMORY
    # ==========================================

    # Check whether the conversation contains
    # both user messages.
    #
    # This verifies that the second invocation
    # retrieved the previous conversation history.

    user_messages = [
        message.content
        for message in response2["messages"]
        if isinstance(message, HumanMessage)
    ]

    assert (
        "I want to find flights from Delhi to Mumbai."
        in user_messages
    ), "First user message was not retained in memory."

    assert (
        "I want to travel on December 15."
        in user_messages
    ), "Second user message was not found in conversation history."


    # ==========================================
    # 8. VERIFY PREVIOUS CONTEXT REACHED GEMINI
    # ==========================================

    # The mock model stores the messages it receives.
    #
    # We inspect the messages from its second invocation.
    # The previous Delhi-to-Mumbai request should be
    # included when the second user message is processed.

    second_call_messages = mock_gemini.calls[1]

    previous_message_found = any(
        isinstance(message, HumanMessage)
        and message.content == "I want to find flights from Delhi to Mumbai."
        for message in second_call_messages
    )

    assert previous_message_found, (
        "Previous conversation was not passed to Gemini."
    )


    # ==========================================
    # 9. DISPLAY COMPLETE CONVERSATION HISTORY
    # ==========================================

    # Print all messages stored in the conversation state.
    #
    # This includes:
    # - First user message.
    # - Assistant responses.
    # - Tool calls and tool results, if any.
    # - Second user message.
    #
    # message.type identifies the message type.
    # message.content contains its actual content.

    print("\nCONVERSATION HISTORY:")

    for message in response2["messages"]:

        print(message.type, ":", message.content)

    # If all assertions pass, the test succeeds.
    print("\nConversation memory test passed!")
