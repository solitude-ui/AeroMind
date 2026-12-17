from fastapi.testclient import TestClient
from unittest.mock import patch

# ==========================================
# ADD BACKEND PATH
# ==========================================
import sys
from pathlib import Path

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

from app.main import app


client = TestClient(app)


def test_chat_endpoint():

    # Mock the LangGraph response
    with patch(
        "app.routes.chat.agent_graph.invoke"
    ) as mock_agent:

        mock_agent.return_value = {
            "messages": [
                type(
                    "Message",
                    (),
                    {"content": "What date would you like to travel?"}
                )()
            ]
        }

        response = client.post(
            "/api/chat",
            json={
                "session_id": "test_user_001",
                "message": "Find flights from Delhi to Mumbai"
            }
        )

        assert response.status_code == 200
        assert response.json()["session_id"] == "test_user_001"
        assert "date" in response.json()["reply"].lower()