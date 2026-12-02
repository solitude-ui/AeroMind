#to run--python -m pytest tests/test_gemini.py -v -s
import sys
import os
from pathlib import Path

from dotenv import load_dotenv

# 1. Add backend path to Python
PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))

# 2. Load Gemini API key from the correct .env
ENV_PATH = BACKEND_PATH / "app" / "api" / ".env"
load_dotenv(ENV_PATH)

# 3. Import Gemini client
from app.agent.gemini_client import call_gemini


# 4. Test Gemini integration
def test_gemini_response():

    messages = [
        {
            "role": "user",
            "content": "Hello AeroMind! What can you do?"
        }
    ]

    response = call_gemini(messages)

    print("\nGemini response:")
    print(response)

    assert response is not None
    assert len(str(response)) > 0
