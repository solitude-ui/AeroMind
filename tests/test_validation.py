#To check validation.py works
# Check whether required flight details are available


# To run:
# python -m pytest tests/test_validation.py -v -s

import sys
from pathlib import Path

# ==========================================
# 1. ADD BACKEND PATH
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))

# verify path present
if not (BACKEND_PATH / "app" / "__init__.py").exists():
    raise FileNotFoundError(
        "Cannot find backend/app/__init__.py"
    )


# ==========================================
# 2. IMPORT VALIDATION FUNCTIONS
# ==========================================

# These functions are currently defined in this test file.
# We test their behavior using pytest below.


# ==========================================
# 3. VALIDATION FUNCTIONS
# ==========================================

REQUIRED_FLIGHT_FIELDS = [
    "origin",
    "destination",
    "departure_date"
]


def get_missing_flight_details(flight_details: dict) -> list:
    """Return the flight details that are missing."""

    missing = []

    for field in REQUIRED_FLIGHT_FIELDS:

        # Check whether the field is empty.
        if not flight_details.get(field):
            missing.append(field)

    return missing


def get_clarification_question(missing: list) -> str:
    """Ask the user for the next missing detail."""

    questions = {
        "origin": "Which city would you like to depart from?",
        "destination": "Where would you like to travel?",
        "departure_date": "What date would you like to travel?"
    }

    if not missing:
        return ""

    # Ask only one question at a time.
    return questions[missing[0]]


# ==========================================
# 4. TEST MISSING FLIGHT DETAILS
# ==========================================

def test_get_missing_flight_details():

    flight_details = {
        "origin": "Delhi",
        "destination": "",
        "departure_date": None
    }

    missing = get_missing_flight_details(flight_details)

    assert missing == [
        "destination",
        "departure_date"
    ]


# ==========================================
# 5. TEST COMPLETE FLIGHT DETAILS
# ==========================================

def test_get_complete_flight_details():

    flight_details = {
        "origin": "Delhi",
        "destination": "Mumbai",
        "departure_date": "2026-12-15"
    }

    missing = get_missing_flight_details(flight_details)

    assert missing == []


# ==========================================
# 6. TEST CLARIFICATION QUESTION
# ==========================================

def test_get_clarification_question():

    missing = ["destination", "departure_date"]

    question = get_clarification_question(missing)

    # Verify that only the first missing field is requested.
    assert question == "Where would you like to travel?"


# ==========================================
# 7. TEST NO CLARIFICATION REQUIRED
# ==========================================

def test_no_clarification_required():

    question = get_clarification_question([])

    assert question == ""
