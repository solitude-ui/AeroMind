#to run--python -m pytest tests/test_multistep.py -v -s
import sys
import os
from pathlib import Path

from dotenv import load_dotenv
#add path 
PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))

#verify path present
if not (BACKEND_PATH / "app" / "__init__.py").exists():
    raise FileNotFoundError(
        "Cannot find backend/app/__init__.py – make sure the package exists."
    )


#import Libraries
from langchain_core.messages import HumanMessage

from app.agent.graph import agent_graph


config = {
    "configurable": {
        "thread_id": "multistep_test_001"
    }
}

result = agent_graph.invoke(
    {
        "messages": [
            HumanMessage(
                content=(
                    "Find flights from Delhi to Mumbai "
                    "on 2026-12-15 and also tell me "
                    "the baggage allowance."
                )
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


print("\nFINAL ANSWER:")

print(result["messages"][-1].content)


print("\nEXECUTION HISTORY:")

for message in result["messages"]:
    print("\nTYPE:", message.type)
    print("CONTENT:", message.content)

    if hasattr(message, "tool_calls"):
        if message.tool_calls:
            print("TOOL CALLS:", message.tool_calls)
