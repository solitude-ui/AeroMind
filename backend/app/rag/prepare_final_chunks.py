
# ============================================================
# AEROMIND - FINAL POLICY CHUNKING PIPELINE
# ============================================================

import json
import hashlib

from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
from langchain_text_splitters import RecursiveCharacterTextSplitter


# Configure project paths

PROJECT_ROOT = Path(__file__).resolve().parents[3]

DATA_ROOT = PROJECT_ROOT / "backend" / "data"

INPUT_FILE = (
    DATA_ROOT
    / "combined_policies"
    / "combined_airline_policies.json"
)

OUTPUT_ROOT = DATA_ROOT / "final_policy_chunks"

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200


# Configure recursive text splitter

splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""],
    length_function=len
)


def save_json(path, content):

    temporary = path.with_suffix(".json.tmp")

    temporary.write_text(
        json.dumps(
            content,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    temporary.replace(path)


def prepare_final_chunks():

    # Load combined policy dataset

    data = json.loads(
        INPUT_FILE.read_text(encoding="utf-8-sig")
    )

    records = data["records"]

    chunks = []
    seen_ids = set()

    errors = []

    airline_counts = Counter()
    category_counts = Counter()
    layer_counts = Counter()

    processed_records = set()

    print("=" * 65)
    print("AEROMIND FINAL POLICY CHUNKING")
    print("=" * 65)

    # Process every eligible policy record

    for record in records:

        record_id = record["record_id"]

        airline = record["airline"]

        category = record["category"]

        layer = record.get(
            "retrieval_layer",
            "source_evidence"
        )

        text = record["text"].strip()

        if not text:

            errors.append({
                "record_id": record_id,
                "reason": "EMPTY_TEXT"
            })

            continue

        # Preserve structured policies without splitting

        if layer == "structured_policy":

            parts = [text]

        else:

            parts = splitter.split_text(text)

        if not parts:

            errors.append({
                "record_id": record_id,
                "reason": "NO_CHUNKS_GENERATED"
            })

            continue

        # Preserve policy scope and conditions

        scope = record.get("travel_scope") or "unspecified"

        conditions = record.get("conditions", [])

        question = record.get("question", "")

        context = (
            f"Airline: {airline}\n"
            f"Category: {category}\n"
            f"Travel scope: {scope}\n"
            f"Question: {question}\n"
            f"Conditions: "
            f"{json.dumps(conditions, ensure_ascii=False)}\n"
        )

        # Generate chunks with stable identifiers

        for index, part in enumerate(parts):

            chunk_text = context + "\n" + part

            chunk_id = hashlib.sha256(
                f"{record_id}|{index}|{chunk_text}".encode(
                    "utf-8"
                )
            ).hexdigest()

            if chunk_id in seen_ids:

                errors.append({
                    "record_id": record_id,
                    "reason": "DUPLICATE_CHUNK_ID"
                })

                continue

            seen_ids.add(chunk_id)

            # Preserve complete source and policy metadata

            metadata = {
                key: value
                for key, value in record.items()
                if key != "text"
            }

            metadata.update({
                "record_id": record_id,
                "airline": airline,
                "category": category,
                "travel_scope": scope,
                "retrieval_layer": layer,
                "chunk_index": index,
                "total_record_chunks": len(parts),
                "conditions": conditions,
                "source_references": record[
                    "source_references"
                ],
                "requires_answer_validation": True,
                "production_retrieval_eligible": False
            })

            chunk = {
                "chunk_id": chunk_id,
                "record_id": record_id,
                "text": chunk_text,
                "metadata": metadata
            }

            chunks.append(chunk)

            processed_records.add(record_id)

            airline_counts[airline] += 1
            category_counts[category] += 1
            layer_counts[layer] += 1

    # Validate complete record coverage

    if len(processed_records) != len(records):

        errors.append({
            "reason": "INCOMPLETE_RECORD_COVERAGE",
            "expected": len(records),
            "processed": len(processed_records)
        })

    if errors:

        print(json.dumps(errors, indent=2))

        raise SystemExit("Chunk validation failed")

    if not chunks:

        raise SystemExit("No chunks generated")

    # Calculate chunk statistics

    lengths = [
        len(chunk["text"])
        for chunk in chunks
    ]

    summary = {
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "dataset_type": "DEVELOPMENT_RAG_CHUNKS",
        "total_airlines": len(airline_counts),
        "input_policy_records": len(records),
        "processed_policy_records": len(
            processed_records
        ),
        "total_chunks": len(chunks),
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "structured_policies_preserved": True,
        "airline_counts": dict(airline_counts),
        "category_counts": dict(category_counts),
        "retrieval_layers": dict(layer_counts),
        "minimum_chunk_characters": min(lengths),
        "maximum_chunk_characters": max(lengths),
        "average_chunk_characters": round(
            sum(lengths) / len(lengths), 2
        ),
        "chunks_with_source_references": sum(
            bool(c["metadata"]["source_references"])
            for c in chunks
        ),
        "duplicate_chunk_ids": 0,
        "errors": errors,
        "gemini_api_calls": 0,
        "embeddings_generated": False,
        "production_ready": False
    }

    OUTPUT_ROOT.mkdir(
        parents=True,
        exist_ok=True
    )

    # Save final chunks and summary

    save_json(
        OUTPUT_ROOT / "final_chunks.json",
        {
            **summary,
            "chunks": chunks
        }
    )

    save_json(
        OUTPUT_ROOT / "chunking_summary.json",
        summary
    )

    print(json.dumps(summary, indent=2))

    print("\nFinal chunking completed successfully!")

    print("Output folder:", OUTPUT_ROOT)


if __name__ == "__main__":

    prepare_final_chunks()
