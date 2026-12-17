# ============================================================
# AEROMIND - AIR INDIA POLICY VERIFICATION
# Reuse existing policy reviews and validate source evidence
# ============================================================

from collections import Counter

from .common_validator import (
    REVIEW_ROOT,
    OUTPUT_ROOT,
    discover_documents,
    extract_document,
    load_json,
    save_json,
    calculate_hash,
    validate_source_url,
    validate_policy_record,
    verify_text_evidence,
    find_duplicate_ids,
    detect_conflicts,
    build_summary,
    ANSWER_VALIDATION_RULES
)

AIRLINE = "Air_India"

ALLOWED_DOMAINS = ["airindia.com"]

INPUT_FOLDER = REVIEW_ROOT / AIRLINE

OUTPUT_FOLDER = OUTPUT_ROOT / AIRLINE


def verify_air_india():

    print("=" * 65)
    print("AIR INDIA - POLICY VERIFICATION")
    print("=" * 65)

    # 1. Load previously reviewed policy datasets

    dataset = load_json(
        INPUT_FOLDER / "air_india_comprehensive_dataset.json"
    )

    pending = load_json(
        INPUT_FOLDER / "air_india_comprehensive_unresolved.json"
    )

    documents = discover_documents(AIRLINE)

    extracted = {}
    errors = []
    records = []
    excluded = []
    seen = set()

    counts = Counter()

    # 2. Extract and validate original documents

    print("\n[1] ORIGINAL SOURCE DOCUMENTS")

    for document in documents:

        try:

            filename = document["filename"]

            if filename in extracted:
                raise ValueError(
                    f"Duplicate source filename: {filename}"
                )

            source = extract_document(document["path"])

            if not source["extraction_success"]:
                raise ValueError("Empty source document")

            extracted[filename] = source

            counts["documents_extracted"] += 1

            print("READ:", filename)

        except Exception as error:

            errors.append({
                "filename": document["filename"],
                "error": str(error)
            })

    # 3. Validate existing structured policy claims

    print("\n[2] STRUCTURED POLICY CLAIMS")

    for claim in dataset["records"]:

        issues = []

        validation = validate_policy_record(
            claim,
            AIRLINE
        )

        issues.extend(validation["issues"])

        if not claim.get("source_file_check_passed"):
            issues.append("PREVIOUS_SOURCE_CHECK_FAILED")

        if not claim.get("development_retrieval_eligible"):
            issues.append("CLAIM_NOT_APPROVED_FOR_DEVELOPMENT")

        if not claim.get("answer"):
            issues.append("MISSING_ANSWER")

        if not claim.get("conditions"):
            issues.append("MISSING_POLICY_CONDITIONS")

        for reference in claim.get("source_references", []):

            filename = reference.get("filename")

            source = extracted.get(filename)

            if source is None:

                issues.append("SOURCE_DOCUMENT_MISSING")
                continue

            if not validate_source_url(
                reference.get("source_url"),
                ALLOWED_DOMAINS
            ):

                issues.append("INVALID_SOURCE_URL")

            expected_hash = reference.get("file_hash")

            if expected_hash and (
                expected_hash != source["file_hash"]
            ):

                issues.append("SOURCE_HASH_MISMATCH")

        record_id = claim.get("record_id")

        if record_id in seen:
            issues.append("DUPLICATE_RECORD_ID")

        if issues:

            excluded.append({
                "record": claim,
                "issues": sorted(set(issues)),
                "retrieval_eligible": False
            })

            continue

        records.append({
            **claim,
            "retrieval_layer": "structured_policy",
            "retrieval_eligible": True,
            "requires_answer_validation": True,
            "production_retrieval_eligible": False
        })

        seen.add(record_id)

        counts["structured_claims_preserved"] += 1

    # 4. Validate original policy context evidence

    print("\n[3] SOURCE POLICY CONTEXTS")

    for context in dataset["source_context_candidates"]:

        issues = []

        filename = context["filename"]

        source = extracted.get(filename)

        if source is None:

            issues.append("SOURCE_DOCUMENT_MISSING")

        else:

            if context["file_hash"] != source["file_hash"]:

                issues.append("SOURCE_HASH_MISMATCH")

            page_number = context.get("page_number")

            if page_number is not None:

                pages = source.get("pages", [])

                if 1 <= page_number <= len(pages):

                    source_text = pages[
                        page_number - 1
                    ]["text"]

                else:

                    source_text = ""

                    issues.append("INVALID_PAGE_NUMBER")

            else:

                source_text = source["text"]

            if not verify_text_evidence(
                context["text"],
                source_text
            ):

                issues.append("SOURCE_TEXT_MISMATCH")

        if not context.get("source_text_match"):

            issues.append("PREVIOUS_SOURCE_MATCH_FAILED")

        if not validate_source_url(
            context.get("source_url"),
            ALLOWED_DOMAINS
        ):

            issues.append("INVALID_SOURCE_URL")

        if context.get("historical_context"):

            issues.append("HISTORICAL_POLICY")

        if filename == "Vistara_Merger_FAQs.html":

            issues.append("HISTORICAL_MERGER_CONTEXT")

        record_id = context["record_id"]

        if record_id in seen:

            issues.append("DUPLICATE_RECORD_ID")

        if issues:

            excluded.append({
                "record": context,
                "issues": sorted(set(issues)),
                "retrieval_eligible": False
            })

            continue

        records.append({
            **context,

            "original_text": context["text"],

            "text": (
                "Airline: Air India\n"
                f"Category: {context['category']}\n"
                f"Heading: {context['heading']}\n"
                f"Policy evidence: {context['text']}"
            ),

            "source_references": [{
                "filename": filename,
                "source_url": context["source_url"],
                "source_heading": context["heading"],
                "page_number": context.get("page_number"),
                "file_hash": context["file_hash"],
                "source_text": context["text"]
            }],

            "retrieval_layer": "source_evidence",
            "retrieval_eligible": True,
            "definitive_answer_eligible": False,
            "requires_answer_validation": True,
            "production_retrieval_eligible": False
        })

        seen.add(record_id)

        counts["source_contexts_validated"] += 1

    # 5. Preserve unresolved baggage policies

    print("\n[4] UNRESOLVED BAGGAGE POLICIES")

    baggage_review = []

    for item in pending["baggage_review"]:

        baggage_review.append({
            **item,
            "retrieval_eligible": False,
            "production_retrieval_eligible": False
        })

        counts["baggage_records_quarantined"] += 1

    # 6. Validate tariff source page evidence

    print("\n[5] TARIFF PDF EVIDENCE")

    tariff_review = []

    for item in pending["tariff_review"]:

        source = extracted.get(item.get("filename"))

        page_number = item.get("source_page")

        page_match = False

        if source and isinstance(page_number, int):

            pages = source.get("pages", [])

            if 1 <= page_number <= len(pages):

                page_match = verify_text_evidence(
                    item.get("source_page_text"),
                    pages[page_number - 1]["text"]
                )

        tariff_review.append({
            **item,
            "current_page_match": page_match,
            "retrieval_eligible": False,
            "production_retrieval_eligible": False,
            "exact_row_review_required": True
        })

        if page_match:

            counts["tariff_source_pages_matched"] += 1

    # 7. Detect duplicate IDs and potential conflicts

    print("\n[6] FINAL DATASET VALIDATION")

    duplicates = find_duplicate_ids(records)

    conflicts = detect_conflicts(records)

    conflict_ids = {
        record_id
        for conflict in conflicts
        for record_id in conflict["record_ids"]
    }

    safe_records = []

    for record in records:

        if record["record_id"] in conflict_ids:

            excluded.append({
                "record": record,
                "issues": ["POTENTIAL_POLICY_CONFLICT"],
                "retrieval_eligible": False
            })

        else:

            safe_records.append(record)

    assert not duplicates

    # 8. Confirm original documents remain unchanged

    unchanged = all(
        calculate_hash(document["path"])
        == document["file_hash"]
        for document in documents
    )

    if not unchanged:

        raise RuntimeError(
            "Original document changed during validation"
        )

    # 9. Preserve all unresolved source evidence

    unresolved = {
        "airline": AIRLINE,
        "baggage_review": baggage_review,
        "tariff_review": tariff_review,
        "restricted_contexts":
            pending["restricted_source_contexts"],
        "original_policy_sections":
            pending["original_policy_sections"],
        "validation_exclusions": excluded,
        "potential_conflicts": conflicts,
        "production_ready": False
    }

    # 10. Generate development retrieval dataset

    result = {
        "airline": AIRLINE,
        "dataset_type": "DEVELOPMENT_RAG_DATASET",
        "total_records": len(safe_records),
        "records": safe_records,
        "answer_validation_rules": ANSWER_VALIDATION_RULES,
        "semantic_verification_completed": False,
        "production_ready": False
    }

    dataset_path = save_json(
        OUTPUT_FOLDER / "air_india_verified_policies.json",
        result
    )

    save_json(
        OUTPUT_FOLDER / "air_india_unresolved_policies.json",
        unresolved
    )

    # 11. Preserve existing RAG test cases

    test_path = (
        INPUT_FOLDER /
        "air_india_comprehensive_qa_tests.json"
    )

    test_count = 0

    if test_path.exists():

        tests = load_json(test_path)

        test_count = len(tests.get("test_cases", []))

        save_json(
            OUTPUT_FOLDER / "air_india_qa_tests.json",
            tests
        )

    # 12. Generate verification summary

    summary = build_summary(
        AIRLINE,
        documents,
        safe_records,
        baggage_review
        + tariff_review
        + pending["restricted_source_contexts"]
        + excluded,
        errors
    )

    summary.update({
        "processing_counts": dict(counts),

        "retrieval_layers": dict(Counter(
            record["retrieval_layer"]
            for record in safe_records
        )),

        "pending_baggage_records": len(baggage_review),
        "pending_tariff_records": len(tariff_review),

        "restricted_contexts": len(
            pending["restricted_source_contexts"]
        ),

        "validation_exclusions": len(excluded),
        "original_documents_unchanged": unchanged,
        "qa_test_cases_preserved": test_count,
        "potential_conflicts": conflicts,
        "rag_tests_executed": 0
    })

    save_json(
        OUTPUT_FOLDER / "air_india_verification_summary.json",
        summary
    )

    import json

    print("\n" + "=" * 65)
    print("AIR INDIA VERIFICATION SUMMARY")
    print("=" * 65)

    print(json.dumps(summary, indent=2))

    print("\nDataset saved:", dataset_path)

    return summary


if __name__ == "__main__":

    verify_air_india()
