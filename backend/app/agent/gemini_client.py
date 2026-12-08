#first ensure
#pip install google-genai langgraph python-dotenv requests instlled in backend
#pip install langchain langchain-core langchain-google-genai-->
#--->use ChatGoogleGenerativeAI for the LangGraph tool-calling workflow. 
#--->It allows Gemini to generate structured tool calls that LangGraph's ToolNode can execute.

#This program act as bridge between Python application and Google's Gemini model.


# backend/app/agent/gemini_client.py

import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing from .env")

#Creates a connection to Gemini using your API key.
client = genai.Client(api_key=API_KEY)

#Tells Gemini which tools are available and what arguments each tool expects.
def get_gemini_tool_schema(name, description, parameters):
    """
    Creates a function declaration that Gemini can understand.
    """

    return types.FunctionDeclaration(
        name=name,
        description=description,
        parameters_json_schema=parameters
    )

#Sends the conversation to Gemini and checks its response.
def call_gemini(messages, functions=None):
    """
    Sends conversation history to Gemini.

    Returns either a normal text response
    or a requested function call.
    """

    contents = []

    for message in messages:
        role = message["role"]

        # Gemini uses 'model' instead of 'assistant'
        if role == "assistant":
            role = "model"

        contents.append(
            types.Content(
                role=role,
                parts=[
                    types.Part.from_text(
                        text=message["content"]
                    )
                ]
            )
        )

    tools = []

    if functions:
        tools = [
            types.Tool(function_declarations=functions)
        ]

    response = client.models.generate_content(
        model=MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            tools=tools if tools else None,
            system_instruction=(
                "You are AeroMind, an intelligent flight "
                "booking assistant. Use available tools when "
                "the user needs external travel information. "
                "Do not invent flight information."
            ),
            automatic_function_calling=(
                types.AutomaticFunctionCallingConfig(
                    disable=True
                )
            )
        )
    )

    function_calls = response.function_calls or []

    if function_calls:
        function_call = function_calls[0]

        return {
            "type": "tool_call",
            "name": function_call.name,
            "args": dict(function_call.args)
        }

    return {
        "type": "text",
        "content": response.text or "I couldn't generate a response."
    }
