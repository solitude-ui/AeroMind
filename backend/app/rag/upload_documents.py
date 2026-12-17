import hashlib
import shutil
import json
from pathlib import Path

from .config import (
    DOCUMENTS_DIR,
    METADATA_DIR,
    AIRLINES,
    CATEGORIES,
    SUPPORTED_FORMATS
)


# Generate a unique file hash
def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for block in iter(lambda: file.read(65536), b""):
            sha256.update(block)

    return sha256.hexdigest()


# Validate the document
def validate_document(file_path, airline, category):

    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError("Document not found")

    if airline not in AIRLINES:
        raise ValueError("Unsupported airline")

    if category not in CATEGORIES:
        raise ValueError("Unsupported category")

    if file_path.suffix.lower() not in SUPPORTED_FORMATS:
        raise ValueError("Unsupported file format")

    if file_path.stat().st_size == 0:
        raise ValueError("Document is empty")

    return True


# Upload and organise the document
def upload_document(file_path, airline, category, source_url=None):

    file_path = Path(file_path)

    validate_document(file_path, airline, category)

    file_hash = calculate_file_hash(file_path)

    # Create the destination folder
    destination_folder = DOCUMENTS_DIR / category / airline

    destination_folder.mkdir(parents=True, exist_ok=True)

    destination_path = destination_folder / file_path.name

    duplicate = False

    # Check for duplicate documents
    for existing_file in destination_folder.iterdir():

        if existing_file.is_file():

            if calculate_file_hash(existing_file) == file_hash:

                destination_path = existing_file
                duplicate = True
                break

    # Copy the document
    if not duplicate:

        if destination_path.exists():

            destination_path = destination_folder / (
                f"{file_path.stem}_{file_hash[:12]}"
                f"{file_path.suffix}"
            )

        if destination_path.exists():
            raise FileExistsError("Destination already exists")

        shutil.copy2(file_path, destination_path)

    # Generate a unique document ID
    document_id = hashlib.sha256(
        f"{airline}:{category}:{file_hash}".encode("utf-8")
    ).hexdigest()

    # Generate document metadata
    metadata = {
        "document_id": document_id,
        "filename": destination_path.name,
        "airline": airline,
        "category": category,
        "file_path": str(destination_path),
        "file_type": destination_path.suffix.lower(),
        "file_hash": file_hash,
        "file_size": destination_path.stat().st_size,
        "source_url": source_url,
        "duplicate": duplicate,
        "verification_status": "PENDING",
        "retrieval_eligible": False,
        "processing_status": "UPLOADED"
    }

    # Define the metadata file
    metadata_path = METADATA_DIR / f"{document_id}.json"

    # Preserve previously recorded metadata
    if metadata_path.exists():

        with open(metadata_path, "r", encoding="utf-8") as file:
            existing_metadata = json.load(file)

        metadata = {**metadata, **existing_metadata}

        metadata["duplicate"] = duplicate
        metadata["file_path"] = str(destination_path)

        if source_url and not metadata.get("source_url"):
            metadata["source_url"] = source_url

    # Save document metadata
    with open(metadata_path, "w", encoding="utf-8") as file:

        json.dump(
            metadata,
            file,
            indent=4,
            ensure_ascii=False
        )

    return metadata