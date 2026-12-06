#to give langchain access to RAG
import os
import httpx

from langchain_core.tools import tool


# Read the RAG API URL from environment variables
RAG_API_URL = os.getenv("RAG_API_URL")

#@tool makes the Python function available to Gemini through LangChain.
@tool
def retrieve_travel_information(query: str) -> dict:
    """
    Retrieve airline and airport policies using the RAG service.
    Use this tool for baggage, cancellation and travel policy questions.
    """

    # Check whether the RAG service URL is configured
    if not RAG_API_URL:
        return {
            "status": "error",
            "message": "RAG service URL is not configured."
        }

    try:
        # Send the question to Member 1's RAG API--httpx.post() sends the question to Member 1's API.
        response = httpx.post(
            RAG_API_URL,
            json={"query": query},  # Confirm field with Member 1
            timeout=20.0
        )

        # Raise an error for unsuccessful HTTP responses
        response.raise_for_status()

        # Convert API response into Python data--retrieves the result
        result = response.json()

        # Return retrieved chunks and their source metadata
        return {
            "status": "success",
            "query": query,
            "results": result
        }

    except httpx.TimeoutException:
        return {
            "status": "error",
            "message": "RAG service timed out."
        }

    except httpx.HTTPError as error:
        return {
            "status": "error",
            "message": f"RAG service request failed: {str(error)}"
        }

    except ValueError:
        return {
            "status": "error",
            "message": "RAG service returned invalid JSON."
        }
