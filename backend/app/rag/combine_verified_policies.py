
# ============================================================
# AEROMIND - COMBINE AIRLINE DEVELOPMENT POLICY DATASETS
# ============================================================

import json
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

PROJECT_ROOT = Path(__file__).resolve().parents[3]

DATA_ROOT = PROJECT_ROOT / "backend" / "data"

INPUT_ROOT = DATA_ROOT / "verified_airline_policies"

OUTPUT_ROOT = DATA_ROOT / "combined_policies"

AIRLINES = [
    "Air_India",
    "Alliance_Air",
    "Air_India_Express",
    "IndiGo",
    "Akasa_Air",
    "Star_Air",
    "Fly91",
    "SpiceJet"
]


def combine_verified_policies():

    combined = []
    seen_ids = set()

    duplicates = []
    excluded = []
    errors = []

    airline_counts = Counter()
    category_counts = Counter()
    layer_counts = Counter()

    print("=" * 65)
    print("AEROMIND COMBINED POLICY DATASET")
    print("=" * 65)

    # Load airline-specific development datasets

    for airline in AIRLINES:

        folder = INPUT_ROOT / airline

        files = sorted(
            folder.glob("*_verified_policies.json")
        )

        if len(files) != 1:

            errors.append({
                "airline": airline,
                "reason": "EXPECTED_ONE_DATASET",
                "files_found": len(files)
            })

            continue

        path = files[0]

        data = json.loads(
            path.read_text(encoding="utf-8-sig")
        )

        records = data["records"]

        accepted = 0

        for record in records:

            # Exclude records not approved for development retrieval

            if (
                record.get("retrieval_eligible") is not True
                or record.get(
                    "development_retrieval_eligible", True
                ) is not True
            ):

                excluded.append(record)
                continue

            # Validate airline identity

            if record.get("airline") != airline:

                errors.append({
                    "airline": airline,
                    "reason": "AIRLINE_MISMATCH",
                    "record_id": record.get("record_id")
                })

                continue

            # Validate essential retrieval fields

            record_id = record.get("record_id")

            if (
                not record_id
                or not str(record.get("text", "")).strip()
                or not record.get("source_references")
            ):

                errors.append({
                    "airline": airline,
                    "reason": "MISSING_REQUIRED_FIELDS",
                    "record_id": record_id
                })

                continue

            # Prevent duplicate record IDs

            if record_id in seen_ids:

                duplicates.append(record_id)
                continue

            seen_ids.add(record_id)

            # Preserve original policy metadata and evidence

            item = dict(record)

            item["dataset_status"] = "DEVELOPMENT_ONLY"

            item["production_retrieval_eligible"] = False

            item["requires_answer_validation"] = True

            combined.append(item)

            accepted += 1

            airline_counts[airline] += 1

            category_counts[
                item.get("category", "unknown")
            ] += 1

            layer_counts[
                item.get("retrieval_layer", "unknown")
            ] += 1

        print(
            airline,
            "| Loaded:", len(records),
            "| Accepted:", accepted
        )

    # Stop if essential dataset checks fail

    if errors or duplicates:

        print("\nVALIDATION FAILED")

        print(json.dumps({
            "errors": errors,
            "duplicate_ids": duplicates
        }, indent=2))

        raise SystemExit(1)

    if not combined:
        raise SystemExit("No eligible policy records found")

    OUTPUT_ROOT.mkdir(
        parents=True,
        exist_ok=True
    )

    summary = {
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "dataset_type": "DEVELOPMENT_RAG_DATASET",
        "total_airlines": len(airline_counts),
        "total_records": len(combined),
        "airline_counts": dict(airline_counts),
        "category_counts": dict(category_counts),
        "retrieval_layers": dict(layer_counts),
        "excluded_records": len(excluded),
        "duplicate_ids": duplicates,
        "errors": errors,
        "historical_airlines_excluded": ["Vistara"],
        "gemini_api_calls": 0,
        "embeddings_generated": False,
        "semantic_verification_completed": False,
        "production_ready": False
    }

    dataset = {
        **summary,
        "records": combined
    }

    # Save combined policy dataset

    outputs = {
        "combined_airline_policies.json": dataset,
        "combined_policy_summary.json": summary,
        "excluded_policy_records.json": {
            "total_records": len(excluded),
            "records": excluded
        }
    }

    for filename, content in outputs.items():

        path = OUTPUT_ROOT / filename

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

    print("\n" + "=" * 65)
    print("COMBINED DATASET SUMMARY")
    print("=" * 65)

    print(json.dumps(summary, indent=2))

    print("\nOutput folder:", OUTPUT_ROOT)


if __name__ == "__main__":
    combine_verified_policies()
