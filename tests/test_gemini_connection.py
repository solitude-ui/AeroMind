
# To run:
# python -m pytest tests/test_gemini_connection.py -v -s

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))


# Verify backend package exists
if not (BACKEND_PATH / "app" / "__init__.py").exists():
    raise FileNotFoundError(
        "Cannot find backend/app/__init__.py"
    )


# Import Gemini model
from app.agent.graph import llm


# ==========================================
# TEST GEMINI API CONNECTION
# ==========================================

def test_gemini_connection():

    # Send a simple message directly to Gemini.
    response = llm.invoke("Reply with only: Gemini connection successful")

    # Print Gemini response.
    print("\nGEMINI RESPONSE:")
    print(response.content)

    # Verify that Gemini returned a response.
    assert response.content
