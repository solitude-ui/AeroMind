
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))

#verify path present
if not (BACKEND_PATH / "app" / "__init__.py").exists():
    raise FileNotFoundError(
        "Cannot find backend/app/__init__.py – make sure the package exists."
    )
#testing Langgraph
from app.agent.graph import agent_graph

initial_state = {
    "messages": [
        {
            "role": "user",
            "content": "Hello AeroMind, how can you help me?",
            "tool_name": None,
            "tool_args": None
        }
    ],

    "current_intent": None,
    "flight_details": {},
    "tool_results": {},
    "pending_tool": None,
    "booking_status": None,
    "error": None,
    "tool_call": None
}

result = agent_graph.invoke(initial_state)

print("\nFINAL STATE:")
print(result)

print("\nASSISTANT RESPONSE:")
print(result["messages"][-1]["content"])
