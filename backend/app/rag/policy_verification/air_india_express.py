from pathlib import Path
# ============================================================
# AEROMIND - AIR INDIA EXPRESS POLICY VERIFICATION
# ============================================================

import json
import re

from collections import Counter, defaultdict
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from .common_validator import (
    DATA_ROOT,
    OUTPUT_ROOT,
    discover_documents,
    extract_document,
    calculate_hash,
    generate_id,
    load_json,
    save_json,
    normalize_text,
    validate_source_url,
    build_summary,
    ANSWER_VALIDATION_RULES
)

AIRLINE = "Air_India_Express"

DOMAINS = ["airindiaexpress.com", "airindiaexpress.in"]

OUTPUT = OUTPUT_ROOT / AIRLINE


def compact(text):

    return re.sub(
        r"\s+", "", normalize_text(str(text))
    )



# BEGIN FINAL POLICY CORRECTION

def apply_final_policy_corrections(
    records, unresolved, sources, counts
):

    from pathlib import Path

    # 1. Resolve punctuation-only FAQ conflicts

    def punctuation_normalized(value):

        return re.sub(
            r"[.!?]+$",
            "",
            normalize_text(value)
        ).strip()

    for item in unresolved[:]:

        if item.get("reason") != "SAME_SCOPE_FAQ_CONFLICT":
            continue

        group = item.get("records", [])

        if not group:
            continue

        answers = {
            punctuation_normalized(record["answer"])
            for record in group
        }

        if len(answers) != 1:
            continue

        record = dict(group[0])

        record["source_references"] = [
            reference
            for member in group
            for reference in member["source_references"]
        ]

        record["correction_status"] = (
            "PUNCTUATION_ONLY_DIFFERENCE_RESOLVED"
        )

        records.append(record)

        unresolved.remove(item)

        counts["faq_conflicts_resolved"] += 1

    # 2. Locate original tariff PDF and metadata

    filename = "Air_India_Express_Fees_and_Charges.pdf"

    item = sources.get(filename)

    if not item:
        raise ValueError("Original tariff PDF missing")

    source = item["source"]

    document = item["document"]

    folder = (
        DATA_ROOT /
        "structured_tariffs" /
        AIRLINE
    )

    datasets = [
        load_json(p)
        for p in folder.glob("*.json")
    ]

    dataset = next(
        (
            d for d in datasets
            if d.get("filename") == filename
        ),
        None
    )

    if not dataset:
        raise ValueError("Tariff dataset missing")

    if dataset["file_hash"] != calculate_hash(
        document["path"]
    ):
        raise ValueError("Tariff PDF hash mismatch")

    url = dataset.get("source_url")

    if not validate_source_url(url, DOMAINS):
        raise ValueError("Invalid tariff source URL")

    page_text = source["pages"][0]["text"]

    common = [
        "Domestic flights within India",
        "Saved tariff PDF snapshot",
        "One-way direct flights",
        "Per passenger per journey unless specified",
        "Taxes included where applicable",
        "Published prices may vary by travel period",
        "Confirm current booking conditions"
    ]

    # 3. Add individually reviewed tariff claims

    def add_claim(
        key, category, question,
        answer, conditions, evidence
    ):

        if not all(
            compact(value) in compact(page_text)
            for value in evidence
        ):

            unresolved.append({
                "policy_key": key,
                "filename": filename,
                "reason": "TARIFF_EVIDENCE_MISMATCH",
                "expected_evidence": evidence,
                "retrieval_eligible": False
            })

            counts["final_evidence_failures"] += 1

            return

        record_id = generate_id(AIRLINE, key)

        if any(
            r["record_id"] == record_id
            for r in records
        ):
            return

        records.append({
            "record_id": record_id,
            "airline": AIRLINE,
            "category": category,
            "policy_key": key,
            "travel_scope": "domestic",
            "question": question,
            "answer": answer,
            "conditions": common + conditions,
            "text": (
                "Airline: Air India Express\n"
                "Travel scope: domestic\n"
                "Question: " + question + "\n"
                "Answer: " + answer + "\n"
                "Conditions: " +
                "; ".join(common + conditions)
            ),
            "source_references": [{
                "filename": filename,
                "source_url": url,
                "page_number": 1,
                "file_hash": source["file_hash"],
                "source_text": page_text
            }],
            "retrieval_layer": "structured_policy",
            "semantic_verification_status":
                "SOURCE_SUPPORTED_DEVELOPMENT_CLAIM",
            "retrieval_eligible": True,
            "development_retrieval_eligible": True,
            "production_retrieval_eligible": False,
            "requires_answer_validation": True
        })

        counts["final_structured_claims_added"] += 1

    # 4. Checked baggage allowances

    add_claim(
        "domestic_standard_checked_baggage",
        "baggage",
        "What is the standard domestic checked baggage allowance?",
        "One piece of checked baggage up to 15 kg.",
        [
            "Lite fares excluded",
            "Business class has a separate allowance"
        ],
        [
            "one piece of checked baggage up to 15kg"
        ]
    )

    add_claim(
        "domestic_business_checked_baggage",
        "baggage",
        "What is domestic business class baggage allowance?",
        "Two pieces of checked baggage up to 25 kg in total.",
        ["Business class"],
        [
            "two pieces of checked baggage up to 25kg"
        ]
    )

    add_claim(
        "domestic_lite_checked_baggage",
        "baggage",
        "Does domestic Lite fare include checked baggage?",
        "Lite fares have no free checked baggage allowance.",
        ["Lite fare"],
        [
            "Lite Fares",
            "nil piece and Allowance"
        ]
    )

    add_claim(
        "domestic_maximum_bag_weight",
        "baggage",
        "What is the maximum individual checked bag weight?",
        "The published maximum individual bag weight is 32 kg.",
        ["Individual bag limit"],
        ["individual item exceeding 32 kg"]
    )

    # 5. Cabin baggage charges

    add_claim(
        "domestic_free_cabin_baggage",
        "baggage",
        "What is the free cabin baggage weight?",
        "The domestic tariff lists 7 kg as free.",
        ["Cabin baggage restrictions apply"],
        ["Cabin Baggage", "7kg", "Free"]
    )

    for weight, amount in [(3, 2100), (5, 3500)]:

        add_claim(
            f"domestic_prebook_cabin_{weight}kg",
            "baggage",
            f"What is the prepaid additional {weight} kg cabin baggage charge?",
            f"INR {amount} for an additional {weight} kg.",
            ["Pre-book cabin baggage"],
            [
                "Cabin Baggage",
                f"+{weight} Kgs",
                str(amount)
            ]
        )

    # 6. Domestic airport baggage charges

    airport_rules = [
        (
            "lite_airport_15kg",
            "What is the airport checked baggage charge for Lite fare 15 kg?",
            "INR 2000 for one piece of 15 kg.",
            ["Lite fare", "Airport purchase"],
            ["Lite", "15 Kgs", "2,000"]
        ),
        (
            "lite_airport_20kg",
            "What is the airport checked baggage charge for Lite fare 20 kg?",
            "INR 5500 for one piece of 20 kg.",
            ["Lite fare", "Airport purchase"],
            ["Lite", "20 Kgs", "5,500"]
        ),
        (
            "airport_excess_perkg",
            "What is the domestic airport excess baggage charge?",
            "Up to INR 850 per kg.",
            ["Airport excess baggage", "Maximum published rate"],
            ["Excess Baggage", "Up to 850"]
        ),
        (
            "airport_additional_piece",
            "What is the airport additional piece handling charge?",
            "INR 1000 per additional piece.",
            ["Airport handling charge"],
            ["Per Additional", "Airport: 1,000"]
        ),
        (
            "gate_baggage",
            "What is the domestic gate baggage charge?",
            "INR 3000.",
            ["Gate baggage"],
            ["Gate Baggage", "3,000"]
        )
    ]

    for key, question, answer, conditions, evidence in airport_rules:

        add_claim(
            key, "baggage", question,
            answer, conditions, evidence
        )

    # 7. International connecting baggage on domestic sector

    for weight, amount in [
        (8, 7000),
        (15, 12500),
        (30, 25000)
    ]:

        add_claim(
            f"domestic_icb_{weight}kg",
            "baggage",
            f"What is the international connecting baggage fee for {weight} kg?",
            f"INR {amount} for additional {weight} kg.",
            [
                "International connecting baggage product",
                "Domestic tariff",
                "International connecting boarding pass verification required"
            ],
            [
                "International Connecting Baggage",
                f"+{weight} Kgs",
                f"{amount:,}",
                "verification of the boarding pass"
            ]
        )

    # 8. Cancellation and modification charges

    add_claim(
        "domestic_value_business_lite_change",
        "cancellation_refund",
        "What is the domestic Value, Business or Lite flight change fee?",
        "The published flight change fee is INR 3500.",
        [
            "Value, Business or Lite fare",
            "Modification up to 2 hours before departure",
            "Other applicable fare conditions remain in force"
        ],
        ["Value / Business / Lite", "3500"]
    )

    add_claim(
        "domestic_value_business_cancel",
        "cancellation_refund",
        "What is the domestic Value or Business cancellation fee?",
        "The published cancellation fee is INR 5000.",
        [
            "Value or Business fare",
            "Cancellation up to 2 hours before departure"
        ],
        ["Value / Business", "5000"]
    )

    add_claim(
        "domestic_lite_cancel",
        "cancellation_refund",
        "Is domestic Lite fare refundable?",
        "The published voluntary cancellation rule provides a refund of taxes only.",
        [
            "Lite fare",
            "Voluntary cancellation",
            "Airline disruption rules may differ"
        ],
        ["Lite", "Taxes Refundable", "Only"]
    )

    add_claim(
        "domestic_flex_cancel",
        "cancellation_refund",
        "What is the domestic Flex cancellation fee?",
        "The published Flex cancellation fee is INR 1500.",
        [
            "Flex fare",
            "Cancellation up to 2 hours before departure"
        ],
        ["Flex", "Flight Cancellation Fee", "1500"]
    )

    # 9. Domestic additional service fees

    service_rules = [
        (
            "infant_fee", "Infant Fee", 3000,
            ["Infant ticket"]
        ),
        (
            "convenience_fee", "Convenience Fee", 325,
            ["Per passenger per segment", "Non-airport rate"]
        ),
        (
            "airport_convenience_fee",
            "Convenience Fee Airport", 250,
            ["Per passenger per segment", "Airport"]
        ),
        (
            "unaccompanied_minor_fee",
            "Unaccompanied Minor", 6000,
            ["Eligibility must be confirmed separately"]
        ),
        (
            "travel_certificate_fee",
            "Travel Certificate", 300, []
        ),
        (
            "fare_lock_fee", "Fare Lock", 500, []
        ),
        (
            "fly_ahead_fee", "Fly Ahead", 1800,
            ["Subject to service eligibility"]
        )
    ]

    for key, label, amount, conditions in service_rules:

        add_claim(
            "domestic_" + key,
            "travel_faqs",
            f"What is the domestic {label} charge?",
            f"The published charge is INR {amount}.",
            conditions,
            [label, str(amount)]
        )

    # 10. Special equipment handling fees

    for pieces in [1, 2, 3]:

        for channel, rate in [
            ("prebook", 2000),
            ("airport", 2500)
        ]:

            amount = pieces * rate

            add_claim(
                f"equipment_{channel}_{pieces}",
                "baggage",
                f"What is the {channel} special equipment handling fee for {pieces} piece(s)?",
                f"INR {amount}.",
                [
                    f"Purchase channel: {channel}",
                    f"Number of pieces: {pieces}",
                    "Handling fee is not necessarily total baggage cost"
                ],
                [
                    "Special Equipment Handling Fee",
                    f"{amount:,}" if channel == "prebook" else str(amount)
                ]
            )

    # 11. Preserve remaining policy ambiguities

    unresolved.append({
        "policy": "Classic and Flex fare change time bands",
        "reason": (
            "The source uses 'Up to 3 Days Of Departure' "
            "and 'Within 3 Days to 2 Hrs Of Departure'. "
            "Do not infer an exact boundary without review."
        ),
        "source_url": url,
        "retrieval_eligible": False
    })

    print(
        "FAQ conflicts resolved:",
        counts["faq_conflicts_resolved"]
    )

    print(
        "New structured claims:",
        counts["final_structured_claims_added"]
    )

    print(
        "Final evidence failures:",
        counts["final_evidence_failures"]
    )

# END FINAL POLICY CORRECTION



def verify_air_india_express():

    documents = discover_documents(AIRLINE)

    records = []
    unresolved = []
    errors = []
    tests = []

    counts = Counter()

    sources = {}

    faq_candidates = []

    print("=" * 65)
    print("AIR INDIA EXPRESS POLICY VERIFICATION")
    print("=" * 65)

    # 1. Extract original documents

    for document in documents:

        path = document["path"]

        filename = document["filename"]

        try:

            source = extract_document(path)

            if not source["extraction_success"]:
                raise ValueError("Empty document")

            sources[filename] = {
                "document": document,
                "source": source
            }

            counts["documents_extracted"] += 1

            print("READ:", filename)

        except Exception as error:

            errors.append({
                "filename": filename,
                "error": str(error)
            })

    # 2. Extract complete HTML FAQ pairs

    for filename, item in sources.items():

        if not filename.lower().endswith(
            (".html", ".htm")
        ):
            continue

        document = item["document"]

        soup = BeautifulSoup(
            Path(document["path"]).read_bytes(),
            "html.parser"
        )

        # Identify the recorded official source

        url = None

        for paragraph in soup.find_all("p"):

            if paragraph.get_text(
                " ", strip=True
            ).startswith("Official source:"):

                link = paragraph.find("a", href=True)

                if link:
                    url = link["href"]

                break

        if not validate_source_url(url, DOMAINS):

            unresolved.append({
                "filename": filename,
                "reason": "INVALID_SOURCE_URL"
            })

            continue

        # Preserve domestic and international scope

        if filename.endswith("_Domestic.html"):

            scope = "domestic"

        elif filename.endswith("_International.html"):

            scope = "international"

        else:

            unresolved.append({
                "filename": filename,
                "reason": "UNKNOWN_TRAVEL_SCOPE"
            })

            continue

        fragment = urlparse(url).fragment.lower()

        expected_fragment = (
            "dom" if scope == "domestic" else "int"
        )

        if fragment != expected_fragment:

            unresolved.append({
                "filename": filename,
                "reason": "SOURCE_SCOPE_MISMATCH"
            })

            continue

        # Extract each FAQ section independently

        for section in soup.select("main section"):

            heading = section.find("h2")

            answer_node = section.select_one(
                ".faq-answer"
            )

            if not heading or not answer_node:

                counts["incomplete_faq_sections"] += 1

                continue

            question = heading.get_text(
                " ", strip=True
            )

            answer = answer_node.get_text(
                "\n", strip=True
            )

            if not question or len(answer) < 5:

                unresolved.append({
                    "filename": filename,
                    "question": question,
                    "reason": "EMPTY_FAQ_ANSWER"
                })

                continue

            # Preserve links and table relationships

            links = [
                {
                    "label": link.get_text(
                        " ", strip=True
                    ),
                    "href": link["href"]
                }
                for link in answer_node.find_all(
                    "a", href=True
                )
            ]

            tables = []

            for table in answer_node.find_all("table"):

                rows = []

                for row in table.find_all("tr"):

                    cells = [
                        {
                            "text": cell.get_text(
                                " ", strip=True
                            ),
                            "rowspan": cell.get(
                                "rowspan", "1"
                            ),
                            "colspan": cell.get(
                                "colspan", "1"
                            )
                        }
                        for cell in row.find_all(
                            ["th", "td"],
                            recursive=False
                        )
                    ]

                    rows.append(cells)

                tables.append(rows)

            # Table-dependent answers require layout review

            if tables:

                unresolved.append({
                    "filename": filename,
                    "question": question,
                    "answer": answer,
                    "tables": tables,
                    "source_url": url,
                    "travel_scope": scope,
                    "reason": "HTML_TABLE_LAYOUT_REVIEW",
                    "retrieval_eligible": False
                })

                counts["table_faqs_quarantined"] += 1

                continue

            record_id = generate_id(
                AIRLINE,
                filename,
                section.get("id", ""),
                question
            )

            conditions = [
                f"Travel scope: {scope}",
                "Air India Express policy only",
                "Preserve all conditions in source answer",
                "Saved official-source-derived snapshot",
                "Current ticket conditions may differ"
            ]

            faq_candidates.append({
                "record_id": record_id,
                "airline": AIRLINE,
                "category": document["category"],
                "travel_scope": scope,
                "question": question,
                "answer": answer,
                "conditions": conditions,
                "text": (
                    f"Airline: Air India Express\n"
                    f"Travel scope: {scope}\n"
                    f"Question: {question}\n"
                    f"Answer: {answer}"
                ),
                "source_references": [{
                    "filename": filename,
                    "source_url": url,
                    "file_hash": document["file_hash"],
                    "source_heading": question,
                    "section_id": section.get("id"),
                    "source_text": answer,
                    "links": links
                }],
                "retrieval_layer": "source_evidence",
                "semantic_verification_status":
                    "SOURCE_FAQ_EXTRACTED",
                "source_scope": "RECOVERED_HTML_SNAPSHOT",
                "retrieval_eligible": True,
                "development_retrieval_eligible": True,
                "production_retrieval_eligible": False,
                "definitive_answer_eligible": False,
                "requires_answer_validation": True
            })

            counts["faq_pairs_extracted"] += 1

    # 3. Detect duplicate and conflicting FAQ answers

    groups = defaultdict(list)

    for record in faq_candidates:

        key = (
            record["travel_scope"],
            normalize_text(record["question"])
        )

        groups[key].append(record)

    for key, group in groups.items():

        answers = {
            normalize_text(record["answer"])
            for record in group
        }

        if len(answers) > 1:

            unresolved.append({
                "reason": "SAME_SCOPE_FAQ_CONFLICT",
                "question": group[0]["question"],
                "travel_scope": key[0],
                "records": group,
                "retrieval_eligible": False
            })

            counts["faq_conflict_groups"] += 1

            continue

        record = group[0]

        for duplicate in group[1:]:

            record["source_references"].extend(
                duplicate["source_references"]
            )

            counts["duplicate_faqs_merged"] += 1

        records.append(record)

        counts["faq_records_accepted"] += 1

    # 4. Load original structured tariff records

    tariff_folder = (
        DATA_ROOT /
        "structured_tariffs" /
        AIRLINE
    )

    try:

        import pdfplumber

    except ImportError:

        pdfplumber = None

    for dataset_path in sorted(
        tariff_folder.glob("*.json")
    ):

        dataset = load_json(dataset_path)

        filename = dataset.get("filename")

        item = sources.get(filename)

        if not item:

            errors.append({
                "filename": filename,
                "error": "Original tariff PDF missing"
            })

            continue

        document = item["document"]

        source = item["source"]

        if dataset.get("file_hash") != source["file_hash"]:

            errors.append({
                "filename": filename,
                "error": "Tariff source hash mismatch"
            })

            continue

        url = dataset.get("source_url")

        if not validate_source_url(url, DOMAINS):

            errors.append({
                "filename": filename,
                "error": "Invalid tariff source URL"
            })

            continue

        tariff_records = dataset.get("records", [])

        counts["tariff_records_loaded"] += len(
            tariff_records
        )

        pdf = (
            pdfplumber.open(document["path"])
            if pdfplumber else None
        )

        # 5. Validate exact PDF row coordinates

        try:

            for index, entry in enumerate(
                tariff_records
            ):

                issues = []

                page_number = entry.get("page_number")

                fields = entry.get("fields", {})

                raw_row = entry.get("raw_row", [])

                coordinates = entry.get(
                    "cell_coordinates", []
                )

                if not (
                    isinstance(page_number, int)
                    and 1 <= page_number
                    <= len(source["pages"])
                ):

                    issues.append("INVALID_PAGE")

                if not fields:

                    issues.append("MISSING_FIELDS")

                if entry.get("missing_columns"):

                    issues.append("MISSING_COLUMNS")

                if entry.get("blank_columns"):

                    issues.append("BLANK_COLUMNS")

                if entry.get("recovered_columns"):

                    issues.append("RECOVERED_COLUMNS")

                if not pdf:

                    issues.append(
                        "PDF_COORDINATE_VALIDATOR_UNAVAILABLE"
                    )

                if not raw_row or (
                    len(raw_row) != len(coordinates)
                ):

                    issues.append(
                        "CELL_COORDINATES_INCOMPLETE"
                    )

                cell_checks = []

                if not issues:

                    page = pdf.pages[page_number - 1]

                    for value, bbox in zip(
                        raw_row, coordinates
                    ):

                        if value is None or not bbox:

                            issues.append(
                                "MISSING_CELL_VALUE"
                            )

                            continue

                        try:

                            actual = page.crop(
                                tuple(bbox)
                            ).extract_text() or ""

                            matched = (
                                compact(value)
                                == compact(actual)
                            )

                            cell_checks.append({
                                "expected": value,
                                "actual": actual,
                                "coordinates": bbox,
                                "matched": matched
                            })

                            if not matched:

                                issues.append(
                                    "CELL_TEXT_MISMATCH"
                                )

                        except Exception:

                            issues.append(
                                "CELL_EXTRACTION_ERROR"
                            )

                # Check that structured values are grounded

                row_text = compact(
                    " ".join(
                        str(value)
                        for value in raw_row
                        if value is not None
                    )
                )

                for value in fields.values():

                    if value is None or value == "":

                        issues.append(
                            "UNSPECIFIED_FIELD"
                        )

                    elif compact(value) not in row_text:

                        issues.append(
                            "FIELD_NOT_IN_SOURCE_ROW"
                        )

                if not entry.get("travel_scope"):

                    issues.append(
                        "MISSING_TRAVEL_SCOPE"
                    )

                if entry.get("currency_conversion"):

                    issues.append(
                        "CURRENCY_CONVERSION_REVIEW"
                    )

                if any(
                    str(value).strip() in [
                        "-", "--", "—", "–"
                    ]
                    for value in fields.values()
                ):

                    issues.append(
                        "DASH_INTERPRETATION_REQUIRED"
                    )

                # Coordinate matching does not establish
                # complete semantic or header verification

                if not issues:

                    counts[
                        "tariff_coordinate_matched"
                    ] += 1

                else:

                    counts[
                        "tariff_coordinate_review_needed"
                    ] += 1

                unresolved.append({
                    "filename": filename,
                    "record_index": index,
                    "page_number": page_number,
                    "original_record": entry,
                    "source_url": url,
                    "cell_checks": cell_checks,
                    "review_issues": sorted(set(
                        issues + [
                            "HEADER_AND_CONDITION_REVIEW_REQUIRED"
                        ]
                    )),
                    "retrieval_eligible": False
                })

                counts["tariff_records_preserved"] += 1

        finally:

            if pdf:
                pdf.close()

        # Preserve tariff policy notes and currency notes

        for key in [
            "policy_notes",
            "currency_exchange_notes"
        ]:

            for note in dataset.get(key, []):

                unresolved.append({
                    "filename": filename,
                    "source_url": url,
                    "group": key,
                    "original_record": note,
                    "reason": "POLICY_NOTE_REVIEW_REQUIRED",
                    "retrieval_eligible": False
                })

                counts["tariff_notes_preserved"] += 1

    apply_final_policy_corrections(records, unresolved, sources, counts)

    # 6. Identify domestic/international differences

    scope_groups = defaultdict(list)

    for record in records:

        scope_groups[
            normalize_text(record["question"])
        ].append(record)

    scope_differences = []

    for group in scope_groups.values():

        scopes = {
            record["travel_scope"]
            for record in group
        }

        answers = {
            normalize_text(record["answer"])
            for record in group
        }

        if len(scopes) > 1 and len(answers) > 1:

            scope_differences.append({
                "question": group[0]["question"],
                "record_ids": [
                    record["record_id"]
                    for record in group
                ],
                "rule": (
                    "Do not merge domestic and "
                    "international answers. Ask the "
                    "user for travel scope if necessary."
                )
            })

    # 7. Generate source-grounded QA tests

    for record in records:

        tests.append({
            "test_id": generate_id(
                "TEST", record["record_id"]
            ),
            "airline": AIRLINE,
            "category": record["category"],
            "travel_scope": record["travel_scope"],
            "question": (
                f"For an Air India Express "
                f"{record['travel_scope']} flight: "
                f"{record['question']}"
            ),
            "expected_answer": record["answer"],
            "required_conditions": record["conditions"],
            "expected_record_ids": [
                record["record_id"]
            ],
            "expected_source_urls": [
                reference["source_url"]
                for reference
                in record["source_references"]
            ],
            "requires_citation": True,
            "execution_status": "NOT_RUN"
        })

    # 8. Verify original documents remain unchanged

    unchanged = all(
        calculate_hash(document["path"])
        == document["file_hash"]
        for document in documents
    )

    assert unchanged, "Original document changed"

    assert len(records) == len({
        record["record_id"]
        for record in records
    }), "Duplicate record IDs"

    # 9. Save final development datasets

    rules = ANSWER_VALIDATION_RULES

    save_json(
        OUTPUT / "air_india_express_verified_policies.json",
        {
            "airline": AIRLINE,
            "dataset_type": "DEVELOPMENT_RAG_DATASET",
            "total_records": len(records),
            "records": records,
            "scope_differences": scope_differences,
            "answer_validation_rules": rules,
            "semantic_verification_completed": False,
            "production_ready": False
        }
    )

    save_json(
        OUTPUT / "air_india_express_unresolved_policies.json",
        {
            "airline": AIRLINE,
            "total_records": len(unresolved),
            "records": unresolved
        }
    )

    save_json(
        OUTPUT / "air_india_express_qa_tests.json",
        {
            "airline": AIRLINE,
            "test_cases": tests
        }
    )

    summary = build_summary(
        AIRLINE,
        documents,
        records,
        unresolved,
        errors
    )

    summary.update({
        "processing_counts": dict(counts),
        "retrieval_layers": dict(Counter(
            record["retrieval_layer"]
            for record in records
        )),
        "travel_scope_counts": dict(Counter(
            record["travel_scope"]
            for record in records
        )),
        "domestic_international_differences":
            len(scope_differences),
        "original_documents_unchanged": unchanged,
        "qa_test_cases": len(tests),
        "rag_tests_executed": 0
    })

    save_json(
        OUTPUT /
        "air_india_express_verification_summary.json",
        summary
    )

    print("\n" + "=" * 65)
    print("AIR INDIA EXPRESS VERIFICATION SUMMARY")
    print("=" * 65)

    print(json.dumps(summary, indent=2))

    print("\nOutput folder:", OUTPUT)

    return summary


if __name__ == "__main__":

    verify_air_india_express()
