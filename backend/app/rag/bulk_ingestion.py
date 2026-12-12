from pathlib import Path
from collections import Counter

from .config import AIRLINES, CATEGORIES, SUPPORTED_FORMATS
from .upload_documents import upload_document, validate_document


# Define the input documents folder
SOURCE_DIR = Path(
    r"D:\project\AeroMind_RAG\AeroMind_Documents"
)


# Include all documents for fresh validation
def select_document(airline, filename):
    return True


# Import multiple airline documents
def bulk_ingest_documents(source_dir=SOURCE_DIR, dry_run=True):

    source_dir = Path(source_dir)

    # Check whether the source folder exists
    if not source_dir.is_dir():
        raise FileNotFoundError("Source folder not found")

    imported = []
    skipped = []
    errors = []

    # Scan all available documents
    for file_path in sorted(source_dir.rglob("*")):

        if not file_path.is_file():
            continue

        relative_path = file_path.relative_to(source_dir)

        parts = relative_path.parts

        # Validate folder structure
        if len(parts) != 3:
            skipped.append(str(relative_path))
            continue

        airline = parts[0]
        category = parts[1].lower()

        # Validate airline and category
        if airline not in AIRLINES or category not in CATEGORIES:
            skipped.append(str(relative_path))
            continue

        # Validate file format
        if file_path.suffix.lower() not in SUPPORTED_FORMATS:
            skipped.append(str(relative_path))
            continue

        # Include documents for fresh validation
        if not select_document(airline, file_path.name):
            skipped.append(str(relative_path))
            continue

        try:

            # Validate the selected document
            validate_document(file_path, airline, category)

            # Validate documents without copying
            if dry_run:

                imported.append({
                    "airline": airline,
                    "category": category,
                    "filename": file_path.name
                })

            else:

                # Upload the document and generate metadata
                metadata = upload_document(
                    file_path=file_path,
                    airline=airline,
                    category=category
                )

                imported.append(metadata)

            print("Selected:", relative_path)

        except Exception as error:

            # Store document validation errors
            errors.append({
                "filename": file_path.name,
                "error": str(error)
            })

    # Display ingestion summary
    print("\n--- BULK INGESTION SUMMARY ---")

    print("Dry run:", dry_run)
    print("Successful records:", len(imported))
    print("Skipped files:", len(skipped))
    print("Errors:", len(errors))

    # Display airline-wise document count
    print("\nAirline-wise count:")

    airline_counts = Counter(
        record["airline"] for record in imported
    )

    for airline, count in sorted(airline_counts.items()):
        print(airline, ":", count)

    # Display category-wise document count
    print("\nCategory-wise count:")

    category_counts = Counter(
        record["category"] for record in imported
    )

    for category, count in sorted(category_counts.items()):
        print(category, ":", count)

    # Display skipped documents
    print("\n--- SKIPPED DOCUMENTS ---")

    for filename in skipped:
        print(filename)

    # Display errors
    print("\n--- ERROR DETAILS ---")

    for error in errors:
        print(error)

    return imported, skipped, errors


# Test ingestion without copying documents
if __name__ == "__main__":
    bulk_ingest_documents(dry_run=True)