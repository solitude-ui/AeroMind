import json
import re
import hashlib
from collections import defaultdict, Counter
from pathlib import Path

from backend.app.rag.config import CHUNKS_DIR


# Define input and output paths
INPUT_FILE = CHUNKS_DIR / "final_chunks.json"

OUTPUT_FILE = CHUNKS_DIR / "duplicate_review.json"


# Normalize whitespace for duplicate comparison
def normalize_text(text):
    return re.sub(r"\s+", " ", text).strip()


# Load existing chunks
def load_chunks():
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


# Identify duplicate content within each airline
def create_duplicate_report(chunks):

    groups = defaultdict(list)

    for chunk in chunks:

        normalized = normalize_text(chunk["text"])

        text_hash = hashlib.sha256(
            normalized.encode("utf-8")
        ).hexdigest()

        key = (chunk["airline"], text_hash)

        groups[key].append(chunk)

    duplicate_groups = []

    for (airline, text_hash), group in groups.items():

        if len(group) < 2:
            continue

        categories = sorted({
            c["category"] for c in group
        })

        filenames = sorted({
            c["filename"] for c in group
        })

        sources = {
            (
                c.get("source_url"),
                c.get("candidate_source_url")
            )
            for c in group
        }

        domestic = any(
            "domestic" in name.lower()
            for name in filenames
        )

        international = any(
            "international" in name.lower()
            for name in filenames
        )

        review_flags = []

        if domestic and international:
            review_flags.append(
                "DOMESTIC_INTERNATIONAL_SCOPE"
            )

        if len(categories) > 1:
            review_flags.append(
                "MULTIPLE_CATEGORIES"
            )

        if len(sources) > 1:
            review_flags.append(
                "MULTIPLE_SOURCE_URLS"
            )

        if not review_flags:
            review_flags.append(
                "CONTEXT_REVIEW_REQUIRED"
            )

        # Preserve every original occurrence
        occurrences = []

        for chunk in group:

            occurrences.append({
                "chunk_id": chunk["chunk_id"],
                "document_id": chunk["document_id"],
                "filename": chunk["filename"],
                "category": chunk["category"],
                "source_url": chunk.get("source_url"),
                "candidate_source_url": chunk.get(
                    "candidate_source_url"
                ),
                "source_verification": chunk.get(
                    "source_verification"
                ),
                "page_number": chunk.get("page_number"),
                "section_title": chunk.get("section_title"),
                "section_index": chunk.get("section_index"),
                "chunk_index": chunk.get("chunk_index"),
                "verification_status": chunk.get(
                    "verification_status"
                )
            })

        duplicate_groups.append({
            "group_id": f"{airline}:{text_hash}",
            "airline": airline,
            "content_hash": text_hash,
            "occurrence_count": len(group),
            "repeated_count": len(group) - 1,
            "categories": categories,
            "filenames": filenames,
            "text": group[0]["text"],
            "review_flags": review_flags,
            "occurrences": occurrences,
            "review_status": "PENDING",
            "deduplication_approved": False
        })

    return duplicate_groups


# Generate and save the review report
def main():

    original_hash = hashlib.sha256(
        INPUT_FILE.read_bytes()
    ).hexdigest()

    chunks = load_chunks()

    duplicate_groups = create_duplicate_report(chunks)

    repeated_count = sum(
        group["repeated_count"]
        for group in duplicate_groups
    )

    airline_counts = Counter()

    for group in duplicate_groups:
        airline_counts[group["airline"]] += (
            group["repeated_count"]
        )

    report = {
        "original_chunks": len(chunks),
        "duplicate_groups": len(duplicate_groups),
        "repeated_chunks": repeated_count,
        "unique_content_groups": (
            len(chunks) - repeated_count
        ),
        "duplicate_percentage": round(
            repeated_count / len(chunks) * 100, 2
        ),
        "airline_wise_duplicates": dict(airline_counts),
        "source_dataset_hash": original_hash,
        "review_status": "PENDING",
        "chunks_removed": 0,
        "groups": duplicate_groups
    }

    # Save report separately
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(
            report,
            f,
            ensure_ascii=False,
            indent=4
        )

    # Verify that the original dataset is unchanged
    current_hash = hashlib.sha256(
        INPUT_FILE.read_bytes()
    ).hexdigest()

    unchanged = original_hash == current_hash

    print("Duplicate review report created!")
    print("Original chunks:", len(chunks))
    print("Duplicate groups:", len(duplicate_groups))
    print("Repeated chunks:", repeated_count)
    print("Unique content groups:",
          len(chunks) - repeated_count)
    print("Chunks removed: 0")
    print("Original dataset unchanged:", unchanged)
    print("Review status: PENDING")
    print("Report saved:", OUTPUT_FILE)


if __name__ == "__main__":
    main()