import json

from collections import Counter

from backend.app.rag.config import (
    METADATA_DIR,
    EXTRACTED_DIR,
    CLEANED_DIR,
    CHUNKS_DIR
)

from backend.app.rag.preprocess import (
    clean_text,
    extract_clean_html,
    preprocess_document
)

from backend.app.rag.chunking import (
    count_tokens,
    generate_hash,
    create_chunks,
    CHUNK_SIZE,
    CHUNK_OVERLAP
)


def save_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temp_path = path.with_suffix(".json.tmp")

    temp_path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    temp_path.replace(path)


def run_pipeline():

    metadata_paths = sorted(
        METADATA_DIR.glob("*.json")
    )

    all_chunks = []
    cleaned_documents = []
    errors = []

    print("Total documents:", len(metadata_paths))

    for metadata_path in metadata_paths:

        metadata = json.loads(
            metadata_path.read_text(
                encoding="utf-8"
            )
        )

        try:

            extracted_path = (
                EXTRACTED_DIR
                / metadata["airline"]
                / metadata["category"]
                / (metadata["document_id"] + ".json")
            )

            extracted = json.loads(
                extracted_path.read_text(
                    encoding="utf-8"
                )
            )

            # Validate document identity
            for field in [
                "document_id",
                "airline",
                "category",
                "file_hash"
            ]:

                if extracted.get(field) != metadata.get(field):

                    raise ValueError(
                        f"Metadata mismatch: {field}"
                    )

            # Preprocess extracted sections
            sections = preprocess_document(
                metadata,
                extracted
            )

            if not sections:

                raise ValueError(
                    "No cleaned sections generated"
                )

            cleaned = {
                **metadata,
                "title": extracted.get("title"),
                "extraction_method": extracted.get(
                    "extraction_method"
                ),
                "sections": sections,
                "total_sections": len(sections),
                "total_characters": sum(
                    len(section["text"])
                    for section in sections
                ),
                "verification_status": "PENDING",
                "retrieval_eligible": False
            }

            # Generate document chunks
            chunks = create_chunks(
                metadata,
                extracted,
                sections
            )

            if not chunks:

                raise ValueError(
                    "No chunks generated"
                )

            cleaned_documents.append(cleaned)

            all_chunks.extend(chunks)

            print(
                "PROCESSED:",
                metadata["filename"],
                "| Sections:", len(sections),
                "| Chunks:", len(chunks)
            )

        except Exception as error:

            errors.append({
                "filename": metadata["filename"],
                "error": str(error)
            })

            print(
                "ERROR:",
                metadata["filename"],
                "|", error
            )

    # Stop if any document failed
    if errors:

        print("\n--- PROCESSING ERRORS ---")

        for error in errors:
            print(error)

        raise ValueError(
            "Processing incomplete. "
            "Final output not saved."
        )

    # Remove exact duplicates within the same document section
    unique_chunks = []
    seen = {}

    for chunk in all_chunks:

        duplicate_key = (
            chunk["document_id"],
            chunk["section_index"],
            chunk["content_hash"]
        )

        if duplicate_key in seen:

            continue

        seen[duplicate_key] = chunk["chunk_id"]

        unique_chunks.append(chunk)

    # Validate final chunk collection
    checks = {
        "all_documents_processed": (
            len(cleaned_documents)
            == len(metadata_paths)
        ),
        "all_documents_represented": (
            len({
                chunk["document_id"]
                for chunk in unique_chunks
            })
            == len(metadata_paths)
        ),
        "unique_chunk_ids": (
            len({
                chunk["chunk_id"]
                for chunk in unique_chunks
            })
            == len(unique_chunks)
        ),
        "non_empty_chunks": all(
            chunk["text"].strip()
            for chunk in unique_chunks
        ),
        "valid_token_limits": all(
            0 < chunk["token_count"] <= CHUNK_SIZE
            for chunk in unique_chunks
        ),
        "policy_review_pending": all(
            chunk["verification_status"] == "PENDING"
            for chunk in unique_chunks
        ),
        "retrieval_disabled": all(
            chunk["retrieval_eligible"] is False
            for chunk in unique_chunks
        )
    }

    print("\n--- FINAL VALIDATION ---")

    for name, passed in checks.items():

        print(
            f"{name}: {'PASS' if passed else 'FAIL'}"
        )

    if not all(checks.values()):

        raise ValueError(
            "Final chunk validation failed"
        )

    # Save cleaned documents in separate batch folder
    cleaned_output_dir = (
        CLEANED_DIR / "prepared_batch"
    )

    for document in cleaned_documents:

        output_path = (
            cleaned_output_dir
            / document["airline"]
            / document["category"]
            / (document["document_id"] + ".json")
        )

        save_json(output_path, document)

    # Save complete chunk collection
    output_path = CHUNKS_DIR / "final_chunks.json"

    save_json(output_path, unique_chunks)

    # Verify saved chunks
    saved_chunks = json.loads(
        output_path.read_text(
            encoding="utf-8"
        )
    )

    if saved_chunks != unique_chunks:

        raise ValueError(
            "Saved chunks verification failed"
        )

    airline_counts = Counter(
        chunk["airline"]
        for chunk in unique_chunks
    )

    category_counts = Counter(
        chunk["category"]
        for chunk in unique_chunks
    )

    token_counts = [
        chunk["token_count"]
        for chunk in unique_chunks
    ]

    # Display airline distribution
    print("\n--- AIRLINE DISTRIBUTION ---")

    for airline, count in sorted(
        airline_counts.items()
    ):

        print(airline, ":", count)

    # Display category distribution
    print("\n--- CATEGORY DISTRIBUTION ---")

    for category, count in sorted(
        category_counts.items()
    ):

        print(category, ":", count)

    # Prepare processing summary
    summary = {
        "total_documents": len(metadata_paths),
        "cleaned_documents": len(cleaned_documents),
        "total_cleaned_sections": sum(
            document["total_sections"]
            for document in cleaned_documents
        ),
        "chunks_before_deduplication": len(all_chunks),
        "duplicates_removed": (
            len(all_chunks) - len(unique_chunks)
        ),
        "final_chunks": len(unique_chunks),
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "tokenizer": "cl100k_base",
        "minimum_tokens": min(token_counts),
        "maximum_tokens": max(token_counts),
        "average_tokens": round(
            sum(token_counts) / len(token_counts),
            2
        ),
        "total_tokens": sum(token_counts),
        "airline_distribution": dict(airline_counts),
        "category_distribution": dict(category_counts),
        "errors": len(errors),
        "validation_checks": checks,
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }

    save_json(
        CHUNKS_DIR / "chunking_summary.json",
        summary
    )

    # Display final summary
    print("\n--- FINAL CHUNKING SUMMARY ---")

    for key, value in summary.items():

        if not isinstance(value, dict):

            print(f"{key}: {value}")

    print("\nCleaned documents:", cleaned_output_dir)
    print("Final chunks saved:", output_path)
    print("Saved JSON verification: PASS")
    print("Original documents modified: False")
    print("Extracted JSON modified: False")
    print("Embeddings generated: False")

    print(
        "\nPREPROCESSING AND CHUNKING "
        "COMPLETED SUCCESSFULLY!"
    )


if __name__ == "__main__":
    run_pipeline()
