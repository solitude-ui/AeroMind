#To help the agent to fill the missing slots or information


# Check whether required flight details are available

REQUIRED_FLIGHT_FIELDS = [
    "origin",
    "destination",
    "departure_date"
]


def get_missing_flight_details(flight_details: dict) -> list:
    """Return the flight details that are missing."""

    missing = []

    for field in REQUIRED_FLIGHT_FIELDS:

        # Check whether the field is empty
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

    # Ask only one question at a time
    return questions[missing[0]]
