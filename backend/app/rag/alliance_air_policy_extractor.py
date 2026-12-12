
import json
import re
import hashlib
import pdfplumber

from pathlib import Path

from backend.app.rag.config import METADATA_DIR

# Define documents requiring structured policy extraction
TARGET_DOCUMENTS = {
    "Alliance_FAQ.pdf": {
        "pages": 8,
        "tables": 4
    },
    "Alliance_Baggage.pdf": {
        "pages": 6,
        "tables": 6
    },
    "Alliance_Air_Restricted_Baggage.pdf": {
        "pages": 5,
        "tables": 2
    }
}

# Normalize extracted text
def normalize_text(value):

    if value is None:
        return None

    return re.sub(r"\s+", " ", str(value)).strip()

# Calculate original document hash
def calculate_file_hash(file_path):

    hasher = hashlib.sha256()

    with open(file_path, "rb") as file:

        for block in iter(
            lambda: file.read(65536),
            b""
        ):
            hasher.update(block)

    return hasher.hexdigest()

# Locate target document metadata
def find_policy_metadata():

    documents = []

    for metadata_path in sorted(
        METADATA_DIR.glob("*.json")
    ):

        metadata = json.loads(
            metadata_path.read_text(encoding="utf-8")
        )

        if (
            metadata.get("airline") == "Alliance_Air"
            and metadata.get("filename") in TARGET_DOCUMENTS
        ):

            documents.append(metadata)

    filenames = [
        document["filename"]
        for document in documents
    ]

    if (
        len(documents) != 3
        or set(filenames) != set(TARGET_DOCUMENTS)
    ):

        raise ValueError(
            "Expected three unique Alliance Air documents"
        )

    return documents

# Create a structured policy record
def create_record(
    page_number,
    section_title,
    record_type,
    fields,
    table_index=None,
    conditions=None,
    conflicts=None,
    extraction_origin="pdf_table"
):

    return {
        "airline": "Alliance_Air",
        "page_number": page_number,
        "table_index": table_index,
        "section_title": section_title,
        "record_type": record_type,
        "fields": fields,
        "conditions": conditions or [],
        "conflicts": conflicts or [],
        "extraction_origin": extraction_origin,
        "requires_semantic_review": True,
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }

# Extract visually reviewed FAQ policies
def extract_faq_records():

    records = []

    fare_families = [
        "Alliance Super Saver",
        "Alliance Value",
        "Alliance Flexible"
    ]

    # Preserve booking class codes
    rbds = {
        "Alliance Super Saver": (
            "EE,E,SS,S,TT,T,UU,U,LL,L,"
            "GG,G,WW,W,VV,V,QQ,Q,KK,K"
        ),
        "Alliance Value": "HH,H,MM,M,BB,B",
        "Alliance Flexible": "YY,Y"
    }

    # Preserve date change policies
    for family in fare_families:

        records.append(create_record(
            page_number=3,
            table_index=0,
            section_title="Domestic Date Change Fees",
            record_type="fare_policy",
            fields={
                "fare_family": family,
                "rbd": rbds[family],
                "free_change_window_hours": 24,
                "minimum_advance_booking_days": 7,
                "free_change_fee": "NIL",
                "published_change_fee": (
                    "NIL"
                    if family == "Alliance Flexible"
                    else (
                        "INR 3000 or basic fare "
                        "(whichever is lower)"
                    )
                ),
                "exact_time_band_applicability": None,
                "currency": "INR"
            },
            conditions=[
                "Fees per person per sector",
                "Rates inclusive of GST",
                "Source displays departure 0-3 days "
                "and departure 4 days and above"
            ],
            conflicts=[
                "FAQ specifies a 24-hour free change "
                "window; revised tariff specifies 48 hours.",
                "Date change table has incomplete "
                "row boundaries; time-band applicability "
                "requires confirmation."
            ],
            extraction_origin="visual_table_review"
        ))

    # Preserve cancellation policies
    for family in fare_families:

        records.append(create_record(
            page_number=3,
            table_index=1,
            section_title="Domestic Cancellation Fees",
            record_type="fare_policy",
            fields={
                "fare_family": family,
                "rbd": rbds[family],
                "free_cancellation_window_hours": 24,
                "minimum_advance_booking_days": 7,
                "free_cancellation_fee": "NIL",
                "departure_0_to_3_days": (
                    "INR 4000 or basic fare "
                    "(whichever is lower)"
                ),
                "departure_4_days_and_above": (
                    "NIL"
                    if family == "Alliance Flexible"
                    else (
                        "INR 3500 or basic fare "
                        "(whichever is lower)"
                    )
                ),
                "currency": "INR"
            },
            conditions=[
                "Fees per person per sector",
                "Rates inclusive of GST"
            ],
            conflicts=[
                "FAQ specifies a 24-hour free cancellation "
                "window; revised tariff specifies 48 hours."
            ],
            extraction_origin="visual_table_review"
        ))

    # Preserve no-show policies
    for family in fare_families:

        records.append(create_record(
            page_number=4,
            table_index=0,
            section_title="Domestic No-show Policy",
            record_type="fare_policy",
            fields={
                "fare_family": family,
                "rbd": rbds[family],
                "change_cancellation_cutoff_hours": 2,
                "no_show_refund": "Only taxes refundable"
            },
            conditions=[
                "Change or cancellation within two hours "
                "of departure attracts no-show charges."
            ],
            extraction_origin="visual_table_review"
        ))

    # Preserve prepaid baggage fee ranges
    ranges = [
        "Up to 5 kg",
        "Above 5 kg to 10 kg",
        "Above 10 kg to 15 kg",
        "Above 15 kg to 20 kg",
        "Above 20 kg to 30 kg"
    ]

    amounts = [3150, 6300, 9450, 12600, 18900]

    for weight, amount in zip(ranges, amounts):

        records.append(create_record(
            page_number=4,
            table_index=1,
            section_title="Domestic Prepaid Excess Baggage",
            record_type="baggage_fee",
            fields={
                "weight_range": weight,
                "amount": amount,
                "currency": "INR",
                "travel_scope": "domestic"
            },
            conditions=[
                "Rates inclusive of GST",
                "Consult baggage policy for route exclusions"
            ],
            extraction_origin="visual_table_review"
        ))

    return records

# Extract baggage allowance and fee tables
def extract_baggage_records(raw_tables):

    records = []

    # Preserve baggage allowance and airport excess fees
    for table in raw_tables:

        page_number = table["page_number"]

        if page_number not in [1, 5]:
            continue

        for row in table["rows"]:

            if len(row) != 2:
                raise ValueError("Unexpected baggage table row")

            conditions = []

            if page_number == 1:

                conditions = [
                    "Per passenger",
                    "Maximum individual checked baggage "
                    "weight is 32 kg",
                    "Subject to aircraft space limitations"
                ]

            elif "LKR" in str(row[0]):

                conditions = [
                    "Source exchange rate: "
                    "1 LKR = 0.25038 INR",
                    "Charges may change with exchange rates"
                ]

            records.append(create_record(
                page_number=page_number,
                table_index=table["table_index"],
                section_title=(
                    "Checked Baggage Allowance"
                    if page_number == 1
                    else "Airport Excess Baggage Charges"
                ),
                record_type=(
                    "baggage_allowance"
                    if page_number == 1
                    else "baggage_fee"
                ),
                fields={
                    "applicability": normalize_text(row[0]),
                    "published_value": normalize_text(row[1])
                },
                conditions=conditions
            ))

    # Preserve domestic prepaid baggage packages
    weights = [5, 10, 15, 20, 30]
    amounts = [3150, 6300, 9450, 12600, 18900]

    for weight, amount in zip(weights, amounts):

        records.append(create_record(
            page_number=6,
            table_index=0,
            section_title="Domestic Prepaid Excess Baggage",
            record_type="baggage_fee",
            fields={
                "travel_scope": "domestic",
                "weight_package": f"Up to {weight} kg",
                "amount": amount,
                "currency": "INR"
            },
            conditions=[
                "Rates inclusive of GST",
                "Not applicable on all sectors "
                "to and from Kullu",
                "Not applicable on Agatti-Kochi "
                "one-way sector",
                "Subject to aircraft load restrictions"
            ],
            extraction_origin="visual_table_review"
        ))

    # Preserve international prepaid baggage ranges
    ranges = [
        "Up to 5 kg",
        "Above 5 kg to 10 kg",
        "Above 10 kg to 15 kg",
        "Above 15 kg to 20 kg"
    ]

    international_rates = [
        {
            "origin": "India",
            "currency": "INR",
            "amounts": ["2640", "5280", "7920", "10560"],
            "conditions": ["Rates inclusive of GST"]
        },
        {
            "origin": "Jaffna",
            "currency": "LKR",
            "amounts": [
                "10543.97",
                "21087.95",
                "31631.92",
                "42175.89"
            ],
            "conditions": [
                "Source exchange rate: "
                "1 LKR = 0.25038 INR",
                "Charges may change with exchange rates"
            ]
        }
    ]

    for rate in international_rates:

        for weight, amount in zip(
            ranges,
            rate["amounts"]
        ):

            records.append(create_record(
                page_number=6,
                table_index=1,
                section_title=(
                    "International Prepaid Excess Baggage"
                ),
                record_type="baggage_fee",
                fields={
                    "travel_scope": "international",
                    "origin": rate["origin"],
                    "weight_range": weight,
                    "amount": amount,
                    "currency": rate["currency"]
                },
                conditions=rate["conditions"],
                extraction_origin="visual_table_review"
            ))

    return records

# Extract restricted baggage policies
def extract_restricted_records(raw_tables):

    records = []

    # Preserve original restriction categories
    for table in raw_tables:

        rows = table["rows"]

        restriction_scope = normalize_text(rows[0][0])

        for row in rows[1:]:

            if len(row) != 2:
                raise ValueError(
                    "Unexpected restricted baggage row"
                )

            records.append(create_record(
                page_number=table["page_number"],
                table_index=table["table_index"],
                section_title=restriction_scope,
                record_type="baggage_restriction",
                fields={
                    "restriction_category": (
                        normalize_text(row[0])
                    ),
                    "restriction_details": (
                        normalize_text(row[1])
                    )
                }
            ))

    # Transcribe the first illustration group
    general_items = [
        "Explosive",
        "Compressed Gas",
        "Flammable Liquid",
        "Matches & Lighters",
        "Oxidizers or organic",
        "Toxic & infectious substances",
        "Power Banks",
        "Security Type Cash Boxes/Bags/Attached Cases",
        "Hover boards",
        "Electro Shock & Disabling Device",
        "Radioactive Material",
        "Corrosives",
        "Magnetized Material",
        "E-Cigarettes"
    ]

    # Transcribe cabin baggage illustration labels
    cabin_items = [
        "Knives",
        "Sharp Objects",
        "Guns",
        "Explosives incl. Fireworks",
        "Screwdrivers & Spanners",
        "Baseball Bats",
        "Pepper Sprays",
        "Tasers",
        "Poison",
        "Bleach",
        "Tools",
        "Ice Skates",
        "Razor Blade",
        "Fuel",
        "Ammunition",
        "Drill",
        "Aerosols of Any Kind",
        "Medicines without Doctor Note",
        "Car Battery",
        "Paint",
        "Chemical",
        "Oil",
        "Ignitable Gas",
        "Illegal Substances"
    ]

    # Preserve image labels without assuming baggage scope
    for item in general_items:

        conflicts = []

        if item == "Power Banks":

            conflicts.append(
                "Page 3 explicitly permits power banks "
                "in hand baggage and prohibits them "
                "in checked baggage. Page 4 illustration "
                "has unclear baggage scope."
            )

        records.append(create_record(
            page_number=4,
            section_title=(
                "Illustration of Strictly Prohibited Items"
            ),
            record_type="illustrated_restriction",
            fields={
                "item": item,
                "baggage_scope": "requires_confirmation"
            },
            conflicts=conflicts,
            extraction_origin="manual_visual_transcription"
        ))

    # Preserve cabin-specific illustration labels
    for item in cabin_items:

        conflicts = []

        if item in [
            "Aerosols of Any Kind",
            "Medicines without Doctor Note"
        ]:

            conflicts.append(
                "Compare with written liquid, medicine "
                "and prescription exceptions on page 3."
            )

        records.append(create_record(
            page_number=4,
            section_title=(
                "Illustrated Prohibited Cabin Baggage Items"
            ),
            record_type="illustrated_restriction",
            fields={
                "item": item,
                "baggage_scope": "cabin"
            },
            conflicts=conflicts,
            extraction_origin="manual_visual_transcription"
        ))

    return records

# Extract original text, tables and structured policies
def extract_policy_document(metadata):

    filename = metadata["filename"]
    file_path = Path(metadata["file_path"])

    if calculate_file_hash(file_path) != metadata["file_hash"]:

        raise ValueError("Original PDF hash mismatch")

    raw_pages = []
    raw_tables = []

    with pdfplumber.open(file_path) as pdf:

        total_pages = len(pdf.pages)

        for page_number, page in enumerate(
            pdf.pages,
            start=1
        ):

            # Preserve original text from every page
            raw_pages.append({
                "page_number": page_number,
                "text": page.extract_text() or "",
                "image_count": len(page.images)
            })

            # Preserve original table cells and coordinates
            for table_index, table in enumerate(
                page.find_tables()
            ):

                raw_tables.append({
                    "page_number": page_number,
                    "table_index": table_index,
                    "bbox": list(table.bbox),
                    "rows": table.extract(),
                    "cell_coordinates": [
                        row.cells for row in table.rows
                    ]
                })

    # Check expected document structure
    expected = TARGET_DOCUMENTS[filename]

    if total_pages != expected["pages"]:

        raise ValueError("Unexpected PDF page count")

    if len(raw_tables) != expected["tables"]:

        raise ValueError("Unexpected PDF table count")

    # Select document-specific policy conversion
    if filename == "Alliance_FAQ.pdf":

        records = extract_faq_records()

    elif filename == "Alliance_Baggage.pdf":

        records = extract_baggage_records(raw_tables)

    else:

        records = extract_restricted_records(raw_tables)

    # Assign unique policy record identifiers
    for index, record in enumerate(records, start=1):

        record["record_id"] = (
            f"{metadata['document_id']}:{index}"
        )

    return {
        "document_id": metadata["document_id"],
        "filename": filename,
        "airline": metadata["airline"],
        "category": metadata["category"],
        "file_path": str(file_path),
        "file_hash": metadata["file_hash"],
        "source_url": metadata.get("source_url"),
        "candidate_source_url": (
            metadata.get("candidate_source_url")
        ),
        "source_verification": (
            metadata.get("source_verification")
        ),
        "total_pages": total_pages,
        "total_tables": len(raw_tables),
        "total_records": len(records),
        "records": records,
        "raw_pages": raw_pages,
        "raw_tables": raw_tables,
        "extraction_method": (
            "alliance_air_structured_policy"
        ),
        "requires_semantic_review": True,
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }

# Validate extracted policy document
def validate_policy_data(data):

    expected_counts = {
        "Alliance_FAQ.pdf": 14,
        "Alliance_Baggage.pdf": 20,
        "Alliance_Air_Restricted_Baggage.pdf": 50
    }

    expected = TARGET_DOCUMENTS[data["filename"]]

    records = data["records"]

    checks = {
        "original_pdf_hash": (
            calculate_file_hash(data["file_path"])
            == data["file_hash"]
        ),
        "total_pages": (
            data["total_pages"] == expected["pages"]
        ),
        "total_tables": (
            len(data["raw_tables"]) == expected["tables"]
        ),
        "total_records": (
            len(records)
            == expected_counts[data["filename"]]
        ),
        "all_pages_preserved": (
            [
                page["page_number"]
                for page in data["raw_pages"]
            ]
            == list(range(1, data["total_pages"] + 1))
        ),
        "unique_record_ids": (
            len({
                record["record_id"]
                for record in records
            }) == len(records)
        ),
        "valid_page_numbers": all(
            1 <= record["page_number"] <= data["total_pages"]
            for record in records
        ),
        "non_empty_fields": all(
            record["fields"]
            for record in records
        ),
        "semantic_review_pending": all(
            record["requires_semantic_review"] is True
            for record in records
        ),
        "policy_verification_pending": all(
            record["verification_status"] == "PENDING"
            for record in records
        ),
        "retrieval_disabled": all(
            record["retrieval_eligible"] is False
            for record in records
        )
    }

    # Validate FAQ-specific records
    if data["filename"] == "Alliance_FAQ.pdf":

        checks["faq_conflicts_preserved"] = (
            sum(bool(record["conflicts"]) for record in records)
            == 6
        )

    # Validate baggage-specific records
    elif data["filename"] == "Alliance_Baggage.pdf":

        checks["domestic_route_exclusions"] = (
            sum(
                "Not applicable on all sectors "
                "to and from Kullu"
                in record["conditions"]
                for record in records
            ) == 5
        )

    # Validate visually transcribed restrictions
    else:

        checks["illustrated_items_preserved"] = (
            sum(
                record["record_type"]
                == "illustrated_restriction"
                for record in records
            ) == 38
        )

        checks["power_bank_conflict_preserved"] = any(
            record["fields"].get("item") == "Power Banks"
            and bool(record["conflicts"])
            for record in records
        )

    return checks

# Run read-only extraction tests
if __name__ == "__main__":

    metadata_list = find_policy_metadata()

    total_records = 0
    total_tables = 0
    total_pages = 0
    passed_documents = 0

    for metadata in metadata_list:

        print("\n" + "=" * 60)
        print("Filename:", metadata["filename"])

        data = extract_policy_document(metadata)

        checks = validate_policy_data(data)

        for name, passed in checks.items():

            print(
                f"{name}: {'PASS' if passed else 'FAIL'}"
            )

        print("Pages:", data["total_pages"])
        print("Tables:", data["total_tables"])
        print("Structured records:", data["total_records"])

        print(
            "Validation:",
            "PASS" if all(checks.values()) else "FAIL"
        )

        if not all(checks.values()):

            raise ValueError(
                f"Validation failed: {metadata['filename']}"
            )

        total_records += data["total_records"]
        total_tables += data["total_tables"]
        total_pages += data["total_pages"]
        passed_documents += 1

    print("\n--- BATCH EXTRACTION SUMMARY ---")

    print("Documents passed:", passed_documents)
    print("Total pages:", total_pages)
    print("Total tables:", total_tables)
    print("Total structured records:", total_records)
    print("Original PDFs modified: False")
    print("Extracted JSON modified: False")
    print("Policy verification: PENDING")
    print("Retrieval eligible: False")

    print("\nAlliance Air policy extraction test completed!")