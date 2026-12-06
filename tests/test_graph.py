
# To run:
# python -m pytest tests/test_graph.py -v -s

import sys
from pathlib import Path

from unittest.mock import patch

import pytest

# ==========================================
# 1. ADD BACKEND PATH
# ==========================================

# Get the project root directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

# Add backend to Python path.
sys.path.insert(0, str(BACKEND_PATH))

# Verify backend application exists.
if not (BACKEND_PATH / "app" / "__init__.py").exists():
    raise FileNotFoundError(
        "Cannot find backend/app/__init__.py"
    )


# ==========================================
# 2. IMPORT REQUIRED MODULES
# ==========================================

from langchain_core.messages import HumanMessage, AIMessage

from app.agent import graph as graph_module
from app.agent.graph import agent_graph, validate_tool_request

# ==========================================
# 3. CREATE MOCK GEMINI MODEL
# ==========================================

class MockGemini:
    """Mock Gemini model for testing without API calls."""

    def __init__(self, response):
        self.response = response

    def invoke(self, messages):
        return self.response
# ==========================================
# 4. TEST NORMAL AGENT RESPONSE
# ==========================================

def test_graph_normal_response(monkeypatch):

    # Mock Gemini response without requesting any tools.
    mock_gemini = MockGemini(
        AIMessage(
            content="Hello! I am AeroMind. How can I help you?"
        )
    )

    # Replace the original Gemini model with the mock.
    monkeypatch.setattr(
        graph_module,
        "llm_with_tools",
        mock_gemini
    )

    result = agent_graph.invoke(
        {
            "messages": [
                HumanMessage(content="Hello AeroMind!")
            ]
        },
        config={
            "configurable": {
                "thread_id": "test_graph_normal"
            }
        }
    )

    final_message = result["messages"][-1]

    assert isinstance(final_message, AIMessage)
    assert "AeroMind" in final_message.content


# ==========================================
# 5. TEST MISSING FLIGHT DETAILS
# ==========================================

def test_graph_missing_flight_details(monkeypatch):

    # Mock Gemini requesting flight search
    # without providing all required details.
    mock_gemini = MockGemini(
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "search_flights",
                    "args": {
                        "origin": "Delhi"
                    },
                    "id": "call_001",
                    "type": "tool_call"
                }
            ]
        )
    )

    # Replace the original Gemini model with the mock.
    monkeypatch.setattr(
        graph_module,
        "llm_with_tools",
        mock_gemini
    )

    result = agent_graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="Find flights from Delhi."
                )
            ]
        },
        config={
            "configurable": {
                "thread_id": "test_graph_missing"
            }
        }
    )

    final_message = result["messages"][-1]

    assert isinstance(final_message, AIMessage)
    assert "Where would you like to travel?" in final_message.content


# ==========================================
# 5. TEST VALID FLIGHT DETAILS
# ==========================================

def test_validate_complete_flight_details():

    # Create an AIMessage containing all required flight details.
    state = {
        "messages": [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_flights",
                        "args": {
                            "origin": "Delhi",
                            "destination": "Mumbai",
                            "departure_date": "2026-12-15"
                        },
                        "id": "call_002",
                        "type": "tool_call"
                    }
                ]
            )
        ]
    }

    # Validate the tool request.
    result = validate_tool_request(state)

    # Verify that no clarification is required.
    assert result == {}
