
import sys
from pathlib import Path

import httpx
import pytest

# Find the project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

# Add backend to Python path
sys.path.insert(0, str(BACKEND_PATH))

# Verify backend application exists
if not (BACKEND_PATH / "app" / "__init__.py").exists():
    raise FileNotFoundError("Backend app folder not found")

from app.agent.rag_tools import retrieve_travel_information


def test_rag_tool_success(monkeypatch):

    # Configure a temporary API URL
    monkeypatch.setattr(
        "app.agent.rag_tools.RAG_API_URL",
        "http://localhost:8001/test"
    )

    # Mock the RAG API response
    def mock_post(*args, **kwargs):
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "text": "Baggage allowance is 15 kg.",
                        "source": "airline_policy.pdf"
                    }
                ]
            }
        )

    monkeypatch.setattr(
        "app.agent.rag_tools.httpx.post",
        mock_post
    )

    # Call the tool
    result = retrieve_travel_information.invoke(
        {"query": "What is the baggage allowance?"}
    )

    # Verify successful retrieval
    assert result["status"] == "success"
    assert len(result["results"]["results"]) == 1
