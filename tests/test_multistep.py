# pytest test that checks whether the agent can:
# 1. Receive a request requiring multiple tools.
# 2. Select search_flights and predict_delay.
# 3. Execute both tools through LangGraph's ToolNode.
# 4. Pass the tool results back to Gemini.
# 5. Generate a final response.


# To run:
# python -m pytest tests/test_multistep.py -v -s

import sys
from pathlib import Path
import importlib

from langchain_core.messages import HumanMessage, AIMessage, ToolMessage


# ==========================================
# 1. BACKEND PATH SETUP
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))

# Verify backend path is present
if not (BACKEND_PATH / "app" / "__init__.py").exists():
    raise FileNotFoundError("Backend app folder not found!")


# ==========================================
# 2. IMPORT GRAPH
# ==========================================

graph_module = importlib.import_module("app.agent.graph")

agent_graph = graph_module.agent_graph


# ==========================================
# 3. MOCK GEMINI RESPONSE
# ==========================================

class MockGemini:

    def __init__(self, responses):
        self.responses = responses

    def invoke(self, messages):
        # Return the next predefined Gemini response
        return self.responses.pop(0)


# ==========================================
# 4. TEST MULTI-TOOL EXECUTION
# ==========================================

def test_multiple_tools_execution(monkeypatch):

    # First Gemini response requests two tools
    tool_response = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "search_flights",
                "args": {
                    "origin": "Delhi",
                    "destination": "Mumbai",
                    "departure_date": "2027-01-15"
                },
                "id": "flight_call_001",
                "type": "tool_call"
            },
            {
                "name": "predict_delay",
                "args": {
                    "flight_number": "AI202"
                },
                "id": "delay_call_001",
                "type": "tool_call"
            }
        ]
    )

    # Second Gemini response is the final answer
    final_response = AIMessage(
        content="Flight search and delay prediction have been completed."
    )

    # Replace the real Gemini model with our mock
    mock_gemini = MockGemini([
        tool_response,
        final_response
    ])

    monkeypatch.setattr(
        graph_module,
        "llm_with_tools",
        mock_gemini
    )

    # Invoke the graph
    result = agent_graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "Find flights from Delhi to Mumbai on "
                        "January 15, 2027, and predict the delay "
                        "for flight AI202."
                    )
                )
            ]
        },
        config={
            "configurable": {
                "thread_id": "test_multistep_001"
            }
        }
    )

    messages = result["messages"]

    # Collect executed tool messages
    executed_tools = [
        message.name
        for message in messages
        if isinstance(message, ToolMessage)
    ]

    # Verify both tools were executed
    assert "search_flights" in executed_tools
    assert "predict_delay" in executed_tools

    # Verify the final assistant response
    assert isinstance(messages[-1], AIMessage)
    assert "completed" in messages[-1].content.lower()

    print("\nExecuted tools:", executed_tools)
    print("Final response:", messages[-1].content)

