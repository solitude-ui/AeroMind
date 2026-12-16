
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.rag.vector_store import VectorStore
from backend.app.rag.retriever import PolicyRetriever
from backend.app.rag.pipeline import RAGPipeline
from backend.app.rag.router import router


# Test the existing RAG components

def run_tests():

    print("=" * 65)
    print("AEROMIND RAG RETRIEVAL TEST PROGRAM")
    print("=" * 65)

    store = VectorStore()
    status = store.get_status()

    print("\nDATABASE STATUS")

    print(json.dumps(status, indent=2))

    print("\nChromaDB connection: PASSED")

    retriever = PolicyRetriever()

    result = retriever.retrieve(
        airline="Air India",
        category="baggage",
        top_k=5
    )

    assert result["filters"]["airline"] == "Air_India"
    assert result["filters"]["category"] == "baggage"

    print("Metadata filtering: PASSED")

    pipeline = RAGPipeline()

    result = pipeline.run(
        question="What is the baggage allowance for Air India?",
        airline="Air India",
        category="baggage"
    )

    if status["stored_vectors"] == 0:

        assert result["status"] == "EMBEDDINGS_PENDING"
        assert result["answer"] is None
        assert result["context"] == []

        print("Empty database handling: PASSED")
        print("Unsupported answer prevention: PASSED")

    print("RAG pipeline execution: PASSED")

    # Create an independent API test application

    app = FastAPI(title="AeroMind Retrieval Test")

    app.include_router(router, prefix="/api")

    client = TestClient(app)

    response = client.get("/api/rag/status")

    assert response.status_code == 200

    print("RAG status endpoint: PASSED")

    response = client.post(
        "/api/rag/retrieve",
        json={
            "query": "What is the baggage allowance for Air India?"
        }
    )

    assert response.status_code == 200

    print("Member 2 request format: PASSED")

    response = client.post(
        "/api/rag/retrieve",
        json={"query": " "}
    )

    assert response.status_code == 422

    print("Invalid query rejection: PASSED")

    print("\nAUTOMATIC TESTS COMPLETED")

    if status["stored_vectors"] == 0:
        print("Actual semantic retrieval: EMBEDDINGS PENDING")
    else:
        print("Actual semantic retrieval: QUERY EMBEDDING REQUIRED")


# Allow the user to test questions interactively

def interactive_test():

    pipeline = RAGPipeline()

    print("\n" + "=" * 65)
    print("AEROMIND INTERACTIVE RAG TEST")
    print("=" * 65)

    print("Enter airline policy questions.")
    print("Type 'exit' to stop.")

    while True:

        question = input("\nYou: ").strip()

        if question.lower() in ["exit", "quit"]:
            print("Test program closed.")
            break

        if not question:
            print("Please enter a valid question.")
            continue

        airline = input(
            "Airline (optional): "
        ).strip() or None

        category = input(
            "Category (optional): "
        ).strip() or None

        try:

            result = pipeline.run(
                question=question,
                airline=airline,
                category=category,
                top_k=5
            )

            print("\nAeroMind RAG:")

            print("Status:", result["status"])

            print(
                "Retrieved chunks:",
                result["retrieved_count"]
            )

            print(
                "Evidence count:",
                result["evidence_count"]
            )

            if result["status"] == "EMBEDDINGS_PENDING":

                print(
                    "Policy retrieval is unavailable because "
                    "embeddings have not been stored."
                )

            elif result["status"] == "QUERY_EMBEDDING_REQUIRED":

                print(
                    "Automatic query embedding generation "
                    "is not implemented yet."
                )

            else:

                print("Message:", result.get("message"))

            # Display retrieved policy evidence

            for item in result.get("context", []):

                print("\nRetrieved policy:")

                print(item.get("policy_text"))

                print(
                    "Similarity score:",
                    item.get("similarity_score")
                )

            # Display available source citations

            print("\nSource citations:")

            print(
                json.dumps(
                    result.get("citations", []),
                    indent=2,
                    ensure_ascii=False
                )
            )

            print(
                "Answer:",
                result.get("answer")
            )

        except Exception as error:

            print("Error:", str(error))


# Run the complete test program

if __name__ == "__main__":

    run_tests()

    interactive_test()
