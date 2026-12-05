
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

# Same thread ID = same conversation
config = {
    "configurable": {
        "thread_id": "test_user_001"
    }
}

# Execute the graph with conversation configuration
result = agent_graph.invoke(
    initial_state,
    config=config
)

# Execute the LangGraph workflow
result = agent_graph.invoke(
    initial_state,
    config=config
)

#Langchain libraries
from langchain_core.messages import HumanMessage, AIMessage
# Display only the text conversation
print("\n========== AEROMIND CONVERSATION ==========\n")

for message in result["messages"]:

    if isinstance(message, HumanMessage):
        print(f"USER: {message.content}\n")

    elif isinstance(message, AIMessage):

        # Display only normal text responses
        if isinstance(message.content, str):
            print(f"AEROMIND: {message.content}\n")

        # Handle Gemini responses containing text blocks
        elif isinstance(message.content, list):
            for block in message.content:
                if isinstance(block, dict) and block.get("type") == "text":
                    print(f"AEROMIND: {block['text']}\n")

print("===========================================\n")