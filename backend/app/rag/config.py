import os
from pathlib import Path
from dotenv import load_dotenv


# Locate the project root
BASE_DIR = Path(__file__).resolve().parents[3]


# Load environment variables
load_dotenv(BASE_DIR / ".env")


# Define the airline documents folder
DOCUMENTS_DIR = BASE_DIR / "documents"


# Define generated data folders
DATA_DIR = BASE_DIR / "backend" / "data"

EXTRACTED_DIR = DATA_DIR / "extracted"

CLEANED_DIR = DATA_DIR / "cleaned"

CHUNKS_DIR = DATA_DIR / "chunks"

CHROMA_DIR = DATA_DIR / "chromadb"

METADATA_DIR = DATA_DIR / "metadata"


# Create required folders
for folder in [
    DOCUMENTS_DIR,
    EXTRACTED_DIR,
    CLEANED_DIR,
    CHUNKS_DIR,
    CHROMA_DIR,
    METADATA_DIR
]:
    folder.mkdir(parents=True, exist_ok=True)


# Define supported airlines
AIRLINES = [
    "IndiGo",
    "Air_India",
    "Air_India_Express",
    "Akasa_Air",
    "SpiceJet",
    "Star_Air",
    "Alliance_Air",
    "Fly91"
]


# Define document categories
CATEGORIES = [
    "baggage",
    "cancellation_refund",
    "checkin",
    "travel_faqs"
]


# Define supported file formats
SUPPORTED_FORMATS = {
    ".pdf",
    ".html",
    ".htm",
    ".txt"
}


# Configure chunking
CHUNK_SIZE = 1024
CHUNK_OVERLAP = 150


# Configure Gemini
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL")


# Configure ChromaDB
COLLECTION_NAME = "airline_policies"


# Configure retrieval
TOP_K = 5


# Configure PostgreSQL
DATABASE_URL = os.getenv("DATABASE_URL")