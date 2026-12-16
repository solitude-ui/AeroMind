# ============================================================
# AEROMIND - ALLIANCE AIR POLICY VERIFICATION
# ============================================================

import json

from collections import Counter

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
    verify_text_evidence,
    validate_source_url,
    build_summary,
    ANSWER_VALIDATION_RULES
)

AIRLINE = "Alliance_Air"

DOMAINS = ["allianceair.in"]

OUTPUT = OUTPUT_ROOT / AIRLINE

BAGGAGE = "Alliance_Baggage.pdf"

GUIDE = "Alliance_Air_Checkin_Travel_Guide.pdf"

FAQ = "Alliance_FAQ.pdf"

TARIFF = "Alliance_Air_Domestic_Tariff_Sheet_2026.pdf"



# BEGIN LATEST ALLIANCE AIR POLICY UPDATE

def add_latest_policies(records, tests, unresolved, counts):

    from .common_validator import PROJECT_ROOT

    root = (
        PROJECT_ROOT /
        "verification_sources" /
        AIRLINE
    )

    manifest = load_json(
        root / "official_source_manifest.json"
    )

    source_map = {
        item["filename"]: item
        for item in manifest["sources"]
    }

    # Exact snapshots reviewed for this update

    expected_hashes = {
        "Alliance_Air_Tariff_December2026.pdf":
            "8eea7ad22ae6ad49cc7612b11076439fa398b8234688a1ce27bff6d8dd9dfbe7",

        "Alliance_Air_Unbundle_Services_May2026.pdf":
            "f5cf397a7214d860d6d3c82d68c66d8976a526c470d2892b7e39307cb3deba07"
    }

    latest = {}

    # 1. Validate the reviewed source snapshots

    for filename, expected_hash in expected_hashes.items():

        item = source_map.get(filename)

        if not item:
            raise ValueError(
                f"Latest source missing: {filename}"
            )

        path = PROJECT_ROOT / item["path"]

        actual_hash = calculate_hash(path)

        if actual_hash != expected_hash:
            raise ValueError(
                f"Reviewed snapshot changed: {filename}"
            )

        if actual_hash != item["file_hash"]:
            raise ValueError(
                f"Manifest hash mismatch: {filename}"
            )

        if not validate_source_url(
            item["source_url"], DOMAINS
        ):
            raise ValueError(
                f"Invalid source URL: {filename}"
            )

        latest[filename] = {
            **extract_document(path),
            "source_url": item["source_url"]
        }

        counts["latest_sources_validated"] += 1

    tariff = "Alliance_Air_Tariff_December2026.pdf"

    services = "Alliance_Air_Unbundle_Services_May2026.pdf"

    # 2. Define source-grounded claim creation

    def add(
        key, filename, page, category,
        question, answer, conditions, evidence
    ):

        source = latest[filename]

        page_text = source["pages"][page - 1]["text"]

        if not all(
            verify_text_evidence(value, page_text)
            for value in evidence
        ):

            unresolved.append({
                "policy_key": key,
                "filename": filename,
                "page_number": page,
                "reason": "LATEST_EVIDENCE_MISMATCH",
                "retrieval_eligible": False
            })

            counts["latest_evidence_failures"] += 1

            return False

        record_id = generate_id(AIRLINE, key)

        records.append({
            "record_id": record_id,
            "airline": AIRLINE,
            "category": category,
            "policy_key": key,
            "question": question,
            "answer": answer,
            "conditions": conditions,
            "text": (
                question + "\n" + answer +
                "\nConditions: " +
                "; ".join(conditions)
            ),
            "source_references": [{
                "filename": filename,
                "source_url": source["source_url"],
                "page_number": page,
                "file_hash": source["file_hash"],
                "source_text": page_text
            }],
            "retrieval_layer": "structured_policy",
            "semantic_verification_status":
                "REVIEWED_SNAPSHOT_CLAIM",
            "retrieval_eligible": True,
            "development_retrieval_eligible": True,
            "production_retrieval_eligible": False,
            "requires_answer_validation": True
        })

        tests.append({
            "test_id": generate_id("TEST", record_id),
            "airline": AIRLINE,
            "category": category,
            "question": question,
            "expected_answer": answer,
            "required_conditions": conditions,
            "expected_record_ids": [record_id],
            "expected_source_urls": [
                source["source_url"]
            ],
            "requires_citation": True,
            "execution_status": "NOT_RUN"
        })

        counts["latest_claims_added"] += 1

        return True

    # 3. Verify latest domestic fare rules

    category = "cancellation_refund"

    common = [
        "Domestic travel",
        "Tariff updated 01 December 2026",
        "Charges per person per sector",
        "Applicable ticket conditions must be checked",
        "Fees subject to change"
    ]

    # Free change and cancellation window

    free_window_ok = add(
        "latest_free_change_cancellation",
        tariff, 3, category,
        "Can I change or cancel an Alliance Air ticket free?",
        "Change and cancellation fees are NIL within "
        "48 hours of booking when booked at least "
        "7 days before travel.",
        common + [
            "Super Saver, Value and Flexible fare families",
            "Fare difference may apply for reissuance"
        ],
        ["48 hours", "7 days", "NIL"]
    )

    # Cancellation charges for each fare family

    fare_families = [
        "Alliance Super Saver",
        "Alliance Value",
        "Alliance Flexible"
    ]

    for fare in fare_families:

        key = fare.lower().replace(" ", "_")

        add(
            key + "_cancel_0_3_days",
            tariff, 3, category,
            f"What is {fare} cancellation charge "
            "0 to 3 days before departure?",
            "INR 4000 or basic fare, whichever is lower.",
            common + [
                fare,
                "Departure 0-3 days",
                "Eligible 48-hour free window takes priority",
                "No-show rules apply within 2 hours"
            ],
            [fare, "Departure 0-3 days", "INR 4000"]
        )

        amount = (
            "NIL"
            if fare == "Alliance Flexible"
            else "INR 3500 or basic fare, whichever is lower."
        )

        add(
            key + "_cancel_4_days",
            tariff, 3, category,
            f"What is {fare} cancellation charge "
            "4 or more days before departure?",
            amount,
            common + [
                fare,
                "Departure 4 days and above",
                "Eligible 48-hour free window takes priority"
            ],
            [
                fare,
                "Departure 4 days",
                "NIL" if fare == "Alliance Flexible"
                else "INR 3500"
            ]
        )

    # Flexible fare change fee

    add(
        "flexible_change_fee",
        tariff, 3, category,
        "What is the Alliance Flexible change fee?",
        "The published change fee is NIL.",
        common + [
            "Alliance Flexible fare",
            "Fare difference may apply",
            "No-show rules apply within 2 hours"
        ],
        ["Alliance Flexible", "Change Fees", "NIL"]
    )

    # No-show and cancellation deadline

    add(
        "latest_no_show",
        tariff, 3, category,
        "What refund is available for an Alliance Air no-show?",
        "Only taxes are refundable under the published "
        "domestic no-show rules.",
        common + fare_families,
        ["No Show", "Only taxes refundable"]
    )

    add(
        "latest_change_cancel_deadline",
        tariff, 3, category,
        "Until when can I change or cancel my ticket?",
        "Change or cancellation is allowed until "
        "2 hours before departure. Within 2 hours, "
        "no-show charges apply.",
        common + fare_families,
        ["2 hours before", "no show charges will apply"]
    )

    # Infant ticket cancellation

    add(
        "infant_ticket_cancellation",
        tariff, 3, category,
        "Is there a cancellation fee for infant tickets?",
        "No revalidation or cancellation fee is "
        "applicable on infant tickets.",
        common + ["Infant ticket"],
        ["Cancellation Fee applicable on Infant Tickets"]
    )

    # Flight disruption refund conditions

    disruption_rules = [
        (
            "alternate_arrangement",
            "Will I get a refund if Alliance Air arranges "
            "alternate transport?",
            "The published tariff states no refund when "
            "alternate arrangements are made by the airline.",
            "Alternate arrangements are made by the Airline"
        ),
        (
            "returned_to_origin",
            "What refund applies if I am returned "
            "to my departure airport?",
            "Full amount is refundable when the passenger "
            "is taken back to the point of origin by the "
            "first available service.",
            "point of origin by the first available service"
        ),
        (
            "own_arrangement_cancelled_sector",
            "What refund applies if I arrange travel "
            "for a cancelled sector?",
            "The tariff states refund of basic fare "
            "for the cancelled sector.",
            "Refund of Basic fare for the cancelled sector"
        ),
        (
            "destination_not_reached",
            "What refund applies if I am not taken "
            "to my ticketed destination?",
            "When the passenger makes their own arrangement, "
            "the tariff provides full refund in the respective "
            "RBD with unutilized non-airline taxes, if any.",
            "unutilized non-airline taxes"
        )
    ]

    for key, question, answer, evidence in disruption_rules:

        add(
            key,
            tariff, 3, category,
            question, answer,
            common + [
                "Flight disruption",
                "Exact disruption scenario must match",
                "Other applicable passenger rights may apply"
            ],
            [evidence]
        )

    # 4. Verify fuel surcharge

    fuel_rules = [
        ("upto_1_hour", "Up to 1 hour", 549),
        ("1_to_2_hours", "More than 1 hour up to 2 hours", 649),
        ("above_2_hours", "More than 2 hours", 749)
    ]

    for key, duration, amount in fuel_rules:

        add(
            "fuel_" + key,
            tariff, 2, category,
            f"What is the published fuel surcharge "
            f"for a flight lasting {duration}?",
            f"INR {amount} per sector per passenger.",
            [
                duration,
                "Infants excluded",
                "UDAN sectors excluded",
                "December 2026 tariff"
            ],
            ["Fuel Surcharge", f"INR {amount}"]
        )

    # 5. Verify prepaid baggage charges

    ancillary_conditions = [
        "Domestic flights",
        "Effective 01 May 2026",
        "GST inclusive",
        "Per sector per passenger",
        "Adults and children only",
        "Not applicable to infants",
        "Subject to availability",
        "Not available on some sectors",
        "Non-transferable and non-endorsable",
        "Refundable only in case of airline cancellation"
    ]

    prepaid_rates = {
        5: 3150,
        10: 6300,
        15: 9450,
        20: 12600,
        30: 18900
    }

    for weight, amount in prepaid_rates.items():

        add(
            f"prepaid_baggage_{weight}kg",
            services, 1, "baggage",
            f"What is Alliance Air prepaid baggage charge "
            f"for up to {weight} kg?",
            f"INR {amount} for up to {weight} kg.",
            ancillary_conditions + [
                "Pre-purchase up to 4 hours before departure"
            ],
            ["Pre-paid Excess Baggage", str(amount)]
        )

    add(
        "prepaid_baggage_deadline",
        services, 1, "baggage",
        "Until when can I purchase prepaid baggage?",
        "Up to 4 hours before domestic flight departure.",
        ancillary_conditions,
        ["4 hrs prior to Domestic flight departure"]
    )

    add(
        "prepaid_baggage_refund",
        services, 1, "baggage",
        "Is Alliance Air prepaid baggage refundable?",
        "The published ancillary rules state that "
        "it is refundable only in case of airline cancellation.",
        ancillary_conditions,
        ["Refundable only incase of airline cancellation"]
    )

    add(
        "unaccompanied_minor_fee",
        services, 1, "travel_faqs",
        "What is Alliance Air unaccompanied minor fee?",
        "INR 4999, inclusive of GST.",
        ancillary_conditions,
        ["UMNR Fee", "INR 4999"]
    )

    add(
        "dornier_preferred_seat",
        services, 1, "travel_faqs",
        "Is there a preferred seat charge on DO-228?",
        "The published service document states that "
        "no preferred seat charge is applicable on DO-228.",
        ["DO-228 aircraft", "May 2026 service policy"],
        ["No Preferred Seat charge is applicable on DO-228"]
    )

    # 6. Replace superseded free-change claim

    if free_window_ok:

        old_ids = {
            record["record_id"]
            for record in records
            if record.get("policy_key") ==
            "revised_free_change_window"
        }

        for record in records[:]:

            if record["record_id"] in old_ids:

                unresolved.append({
                    "original_record": record,
                    "reason": "SUPERSEDED_BY_DECEMBER_TARIFF",
                    "retrieval_eligible": False
                })

                records.remove(record)

                counts["superseded_claims_removed"] += 1

        tests[:] = [
            test for test in tests
            if not old_ids.intersection(
                test.get("expected_record_ids", [])
            )
        ]

    # 7. Preserve unresolved source ambiguity

    unresolved.append({
        "policy": "Super Saver and Value change fee",
        "reason": (
            "The tariff wording combines INR 3000, "
            "basic fare, fare difference and whichever "
            "is lower. Exact calculation requires clarification."
        ),
        "source_url": latest[tariff]["source_url"],
        "page_number": 3,
        "retrieval_eligible": False
    })

    unresolved.append({
        "policy": "Lost or damaged baggage compensation",
        "reason": (
            "Downloaded baggage information HTML "
            "links to a separate policy document. "
            "Compensation amounts not verified."
        ),
        "retrieval_eligible": False
    })

    print("Latest policy claims added:",
          counts["latest_claims_added"])

    print("Latest evidence failures:",
          counts["latest_evidence_failures"])

# END LATEST ALLIANCE AIR POLICY UPDATE



def verify_alliance_air():

    documents = discover_documents(AIRLINE)

    sources = {}
    metadata = {}
    records = []
    unresolved = []
    errors = []
    tests = []
    counts = Counter()

    print("=" * 65)
    print("ALLIANCE AIR POLICY VERIFICATION")
    print("=" * 65)

    # 1. Extract original source documents

    for document in documents:

        try:

            source = extract_document(document["path"])

            if not source["extraction_success"]:
                raise ValueError("Empty source document")

            sources[document["filename"]] = source

            metadata[document["filename"]] = document

            print("READ:", document["filename"])

        except Exception as error:

            errors.append({
                "filename": document["filename"],
                "error": str(error)
            })

    # 2. Load existing structured policy and tariff datasets

    datasets = []

    urls = {
        GUIDE: "https://www.allianceair.in/travel"
    }

    for directory in [
        "structured_policies",
        "structured_tariffs"
    ]:

        folder = DATA_ROOT / directory / AIRLINE

        for path in sorted(folder.glob("*.json")):

            data = load_json(path)

            filename = data.get("filename")

            source = sources.get(filename)

            if not source:

                errors.append({
                    "file": path.name,
                    "error": "Original source missing"
                })

                continue

            if data.get("file_hash") != source["file_hash"]:

                errors.append({
                    "file": path.name,
                    "error": "Source hash mismatch"
                })

                continue

            url = data.get("source_url")

            if validate_source_url(url, DOMAINS):

                urls[filename] = url

            datasets.append((directory, data))

            counts["structured_datasets_loaded"] += 1

    # 3. Create source-supported individual claims

    def add_claim(
        key,
        filename,
        page,
        question,
        answer,
        conditions,
        evidence,
        category=None
    ):

        source = sources.get(filename)

        if not source or not urls.get(filename):

            unresolved.append({
                "policy_key": key,
                "reason": "SOURCE_OR_URL_MISSING"
            })

            return

        if not 1 <= page <= len(source["pages"]):

            unresolved.append({
                "policy_key": key,
                "reason": "INVALID_PAGE"
            })

            return

        page_text = source["pages"][page - 1]["text"]

        matched = all(
            verify_text_evidence(value, page_text)
            for value in evidence
        )

        if not matched:

            unresolved.append({
                "policy_key": key,
                "reason": "EVIDENCE_TEXT_MISMATCH",
                "expected_evidence": evidence
            })

            return

        category = (
            category or metadata[filename]["category"]
        )

        record_id = generate_id(AIRLINE, key)

        record = {
            "record_id": record_id,
            "airline": AIRLINE,
            "category": category,
            "policy_key": key,
            "question": question,
            "answer": answer,
            "conditions": conditions,
            "text": (
                question + "\n" + answer +
                "\nConditions: " + "; ".join(conditions)
            ),
            "source_references": [{
                "filename": filename,
                "source_url": urls[filename],
                "page_number": page,
                "file_hash": source["file_hash"],
                "source_text": page_text
            }],
            "retrieval_layer": "structured_policy",
            "semantic_verification_status":
                "REVIEWED_SNAPSHOT_CLAIM",
            "retrieval_eligible": True,
            "development_retrieval_eligible": True,
            "production_retrieval_eligible": False,
            "requires_answer_validation": True
        }

        records.append(record)

        tests.append({
            "test_id": generate_id("TEST", record_id),
            "airline": AIRLINE,
            "category": category,
            "question": question,
            "expected_answer": answer,
            "required_conditions": conditions,
            "expected_record_ids": [record_id],
            "expected_source_urls": [urls[filename]],
            "requires_citation": True,
            "execution_status": "NOT_RUN"
        })

        counts["source_supported_claims"] += 1

    # 4. Verify checked baggage allowances

    add_claim(
        "domestic_checked_baggage",
        BAGGAGE, 1,
        "What is Alliance Air domestic checked baggage allowance?",
        "15 kg per passenger, except Kullu and Dornier flights.",
        [
            "Domestic travel",
            "Kullu and Dornier flights excluded",
            "Maximum individual bag weight 32 kg",
            "Aircraft space limitations apply"
        ],
        ["15Kgs", "Except Kullu & Dornier Flights", "32 kg"]
    )

    add_claim(
        "kullu_checked_baggage",
        BAGGAGE, 1,
        "What is the checked baggage allowance for Kullu?",
        "10 kg per passenger.",
        ["All sectors to and from Kullu"],
        ["All sectors to and from Kullu", "10Kgs"]
    )

    add_claim(
        "dornier_checked_baggage",
        BAGGAGE, 1,
        "What is the checked baggage allowance on Dornier flights?",
        "10 kg per passenger.",
        ["All Dornier flights"],
        ["All Dornier flights", "10Kgs"]
    )

    add_claim(
        "international_checked_baggage",
        BAGGAGE, 1,
        "What is Alliance Air international baggage allowance?",
        "20 kg checked baggage per passenger.",
        ["International flights"],
        ["Alliance Air International Flights", "20Kgs"]
    )

    add_claim(
        "maximum_single_bag_weight",
        BAGGAGE, 1,
        "What is the maximum weight of a single checked bag?",
        "A single checked bag must not exceed 32 kg.",
        ["Aircraft space limitations also apply"],
        ["32 kg"]
    )

    # 5. Verify cabin baggage

    add_claim(
        "cabin_baggage",
        BAGGAGE, 2,
        "What is Alliance Air free cabin baggage allowance?",
        "One piece of hand baggage with a maximum weight of 5 kg.",
        [
            "Permitted dimensions apply",
            "Separate laptop or purse weight is not confirmed",
            "Personal items subject to security regulations"
        ],
        ["one piece of hand baggage", "5kg"]
    )

    add_claim(
        "cabin_dimensions",
        BAGGAGE, 1,
        "What are Alliance Air cabin baggage dimensions?",
        "40 x 30 x 15 cm, with total dimensions of 85 cm.",
        ["Maximum permitted dimensions"],
        ["40 cms", "30 cms", "15 cms", "85 cms"]
    )

    add_claim(
        "checked_dimensions",
        BAGGAGE, 1,
        "What are Alliance Air checked baggage dimensions?",
        "Published dimensions are 80 x 40 x 150 cm, total 270 cm.",
        ["Aircraft space limitations apply"],
        ["80 cms", "40 cms", "150 cms", "270 cms"]
    )

    add_claim(
        "paid_cabin_baggage",
        BAGGAGE, 2,
        "Can I carry more than 5 kg of cabin baggage?",
        "The policy permits more than 5 kg up to 10 kg with applicable airport excess baggage charges.",
        ["Maximum 10 kg", "Permitted dimensions apply"],
        ["more than 5 kg", "10kg", "excess baggage charges"]
    )

    # 6. Verify infant and student baggage

    add_claim(
        "infant_checked_baggage",
        BAGGAGE, 4,
        "Does an infant without a seat receive checked baggage?",
        "No free checked baggage allowance is provided to infants without a seat.",
        ["Infant travelling without a seat"],
        ["Infants without a seat", "free"]
    )

    add_claim(
        "infant_stroller",
        BAGGAGE, 4,
        "Can I carry a stroller for an infant?",
        "Infants are entitled to one collapsible stroller, carrycot or infant car seat.",
        ["One listed item"],
        ["collapsible stroller/carrycot/infant car seat"]
    )

    add_claim(
        "student_baggage",
        BAGGAGE, 4,
        "Does Alliance Air provide extra student baggage?",
        "10 kg additional baggage on eligible student fare tickets.",
        [
            "Valid student ID at booking",
            "Not applicable on Kullu sectors"
        ],
        ["additional baggage of 10kgs", "Kullu sectors"]
    )

    # 7. Verify restricted baggage policies

    add_claim(
        "power_bank",
        BAGGAGE, 3,
        "Can I carry a power bank on Alliance Air?",
        "Power banks are permitted in hand baggage but not checked baggage.",
        ["Applicable security restrictions remain in force"],
        ["Power Banks", "Checked Baggage", "Hand Baggage"]
    )

    add_claim(
        "liquids",
        BAGGAGE, 3,
        "What is the cabin baggage liquid restriction?",
        "Liquids, gels and aerosols exceeding 100 ml are restricted.",
        [
            "Exceptions include prescribed medicines and baby food",
            "Clear resealable one-litre bag",
            "Security screening applies"
        ],
        ["100ml", "baby", "one-liter"]
    )

    # 8. Verify airport excess baggage charges

    add_claim(
        "domestic_excess_baggage",
        BAGGAGE, 5,
        "What is Alliance Air domestic excess baggage charge?",
        "INR 700 per kg, inclusive of GST.",
        [
            "Domestic airport excess baggage",
            "Weight exceeding free baggage allowance"
        ],
        ["INR 700/-Per kg", "Inclusive of GST"]
    )

    add_claim(
        "international_excess_baggage_inr",
        BAGGAGE, 5,
        "What is the international excess baggage rate in INR?",
        "The saved policy publishes INR 750 per kg, inclusive of GST.",
        [
            "International airport excess baggage",
            "Confirm applicable payment currency"
        ],
        ["INR 750/-Per Kg", "Inclusive of GST"]
    )

    add_claim(
        "international_excess_baggage_lkr",
        BAGGAGE, 5,
        "What is the published international excess baggage rate in LKR?",
        "The saved policy publishes LKR 2995.45 per kg.",
        [
            "International airport excess baggage",
            "Rate may change with currency conversion",
            "Not a live currency quotation"
        ],
        ["LKR 2995.45/-Per Kg", "currency conversion"]
    )

    # 9. Verify check-in and booking policies

    add_claim(
        "international_web_checkin",
        GUIDE, 1,
        "When does Alliance Air international web check-in open and close?",
        "Web check-in opens 48 hours before departure and closes 2 hours before international departure.",
        ["International travel"],
        ["48 hours", "2 hours", "International travel"]
    )

    add_claim(
        "domestic_web_checkin",
        GUIDE, 1,
        "When does Alliance Air domestic web check-in close?",
        "Domestic web check-in is permitted up to one hour before departure.",
        ["Domestic travel"],
        ["Domestic travel", "1 hour before departure"]
    )

    add_claim(
        "airport_entry",
        GUIDE, 1,
        "How early can I enter the airport?",
        "The saved travel guide states that passengers can enter four hours before departure.",
        ["Subject to applicable airport regulations"],
        ["4 hours prior to departure"]
    )

    add_claim(
        "reservation_hold",
        FAQ, 1,
        "Can I hold an Alliance Air reservation and pay later?",
        "Reservations can be held for up to 30 minutes before payment must be completed.",
        [
            "Unpaid reservation automatically cancelled",
            "Fares may change when rebooking"
        ],
        ["30 minutes", "auto cancelled"]
    )

    add_claim(
        "open_dated_ticket",
        FAQ, 1,
        "Can I make my Alliance Air ticket open dated?",
        "Alliance Air does not permit open-dated tickets.",
        ["Existing booking segments"],
        ["does not permit open dated tickets"]
    )

    # 10. Handle revised fare policy

    add_claim(
        "revised_free_change_window",
        TARIFF, 3,
        "What is Alliance Air revised free change window?",
        "The revised domestic tariff publishes a 48-hour free change window for bookings made at least seven days before travel.",
        [
            "Revised domestic fare rules",
            "Effective from 26 March 2026",
            "Applicable fare family and booking conditions",
            "Fare difference may apply",
            "Older FAQ publishes 24 hours",
            "Confirm current ticket conditions"
        ],
        ["48 hours", "7 days", "NIL"],
        category="cancellation_refund"
    )

    # 11. Preserve unresolved policy conflicts

    conflicts = [
        {
            "policy": "Laptop and purse allowance",
            "reason": (
                "FAQ and baggage policy differ on whether "
                "laptop or purse is included in 5 kg."
            ),
            "retrieval_eligible": False
        },
        {
            "policy": "Free change and cancellation window",
            "reason": (
                "Older FAQ states 24 hours. Revised tariff "
                "states 48 hours. Historical rules must "
                "not be presented as current."
            ),
            "retrieval_eligible": False
        }
    ]

    # 12. Review existing structured records

    for directory, dataset in datasets:

        filename = dataset["filename"]

        source = sources[filename]

        if directory == "structured_policies":

            groups = {
                "records": dataset.get("records", [])
            }

        else:

            groups = {
                key: dataset.get(key, [])
                for key in [
                    "promotional_fares",
                    "airport_taxes",
                    "chandigarh_raw_rows",
                    "tax_remarks",
                    "revised_fare_policies",
                    "historical_fare_policies",
                    "additional_policy_notes"
                ]
            }

        for group, entries in groups.items():

            for index, entry in enumerate(entries):

                if not isinstance(entry, dict):

                    entry = {"original_value": entry}

                page = entry.get("page_number")

                valid_page = (
                    isinstance(page, int)
                    and 1 <= page <= len(source["pages"])
                )

                unresolved.append({
                    "filename": filename,
                    "group": group,
                    "record_index": index,
                    "original_record": entry,
                    "source_hash_matched": True,
                    "source_page_available": valid_page,
                    "reason":
                        "EXACT_ROW_AND_SEMANTIC_REVIEW_REQUIRED",
                    "retrieval_eligible": False
                })

                counts["existing_records_preserved"] += 1

    # 13. Preserve source evidence pages

    for filename, source in sources.items():

        url = urls.get(filename)

        for page in source["pages"]:

            number = page["page_number"]

            text = page["text"].strip()

            if not text:
                continue

            # Prevent unreviewed numerical tables and
            # conflicting policy pages from entering retrieval.

            blocked = (
                filename == TARIFF
                or filename == BAGGAGE
                or filename == "Alliance_Air_Restricted_Baggage.pdf"
                or filename == FAQ and number in [2, 3, 4]
            )

            if blocked or not url:

                unresolved.append({
                    "filename": filename,
                    "page_number": number,
                    "source_text": text,
                    "source_url": url,
                    "reason": (
                        "TABLE_OR_CONFLICT_REVIEW_REQUIRED"
                        if blocked else
                        "OFFICIAL_DOCUMENT_URL_MISSING"
                    ),
                    "retrieval_eligible": False
                })

                continue

            record_id = generate_id(
                AIRLINE, filename, number, source["file_hash"]
            )

            records.append({
                "record_id": record_id,
                "airline": AIRLINE,
                "category": metadata[filename]["category"],
                "text": text,
                "retrieval_layer": "source_evidence",
                "source_references": [{
                    "filename": filename,
                    "source_url": url,
                    "page_number": number,
                    "file_hash": source["file_hash"],
                    "source_text": text
                }],
                "retrieval_eligible": True,
                "definitive_answer_eligible": False,
                "production_retrieval_eligible": False,
                "requires_answer_validation": True
            })

            counts["source_evidence_pages"] += 1

    add_latest_policies(records, tests, unresolved, counts)

    # 14. Confirm original documents remain unchanged

    unchanged = all(
        calculate_hash(document["path"])
        == document["file_hash"]
        for document in documents
    )

    assert unchanged, "Original document changed"

    assert len(records) == len({
        record["record_id"] for record in records
    })

    # 15. Save final development datasets

    save_json(
        OUTPUT / "alliance_air_verified_policies.json",
        {
            "airline": AIRLINE,
            "dataset_type": "DEVELOPMENT_RAG_DATASET",
            "total_records": len(records),
            "records": records,
            "answer_validation_rules":
                ANSWER_VALIDATION_RULES,
            "known_policy_conflicts": conflicts,
            "semantic_verification_completed": False,
            "production_ready": False
        }
    )

    save_json(
        OUTPUT / "alliance_air_unresolved_policies.json",
        {
            "airline": AIRLINE,
            "records": unresolved,
            "known_policy_conflicts": conflicts
        }
    )

    save_json(
        OUTPUT / "alliance_air_qa_tests.json",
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
        "known_source_conflicts": conflicts,
        "original_documents_unchanged": unchanged,
        "qa_test_cases": len(tests),
        "rag_tests_executed": 0
    })

    save_json(
        OUTPUT / "alliance_air_verification_summary.json",
        summary
    )

    print("\n" + "=" * 65)
    print("ALLIANCE AIR VERIFICATION SUMMARY")
    print("=" * 65)

    print(json.dumps(summary, indent=2))

    print("\nOutput folder:", OUTPUT)

    return summary


if __name__ == "__main__":

    verify_alliance_air()
