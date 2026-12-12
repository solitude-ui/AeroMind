
import json
import re
import hashlib

from pathlib import Path
from collections import Counter

import pdfplumber

from backend.app.rag.config import METADATA_DIR


TARGET_FILENAME = "Air_India_Tariff_Sheet_2026.pdf"


# Normalize extracted text
def normalize_text(text):

    return re.sub(
        r"\s+",
        " ",
        text or ""
    ).strip()


# Calculate original document hash
def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for block in iter(
            lambda: file.read(65536),
            b""
        ):

            sha256.update(block)

    return sha256.hexdigest()


# Locate Air India tariff metadata
def find_tariff_metadata():

    matches = []

    for metadata_path in METADATA_DIR.glob("*.json"):

        metadata = json.loads(
            metadata_path.read_text(
                encoding="utf-8"
            )
        )

        if (
            metadata["filename"] == TARGET_FILENAME
            and metadata["airline"] == "Air_India"
            and metadata["category"]
            == "cancellation_refund"
        ):

            matches.append(metadata)

    if len(matches) != 1:

        raise ValueError(
            f"Expected one tariff document, "
            f"found {len(matches)}"
        )

    return matches[0]


# Normalize table cells
def normalize_table(table):

    return [
        [
            normalize_text(cell)
            for cell in row
        ]
        for row in table
    ]


# Create common record metadata
def record_metadata(page_number, record_type):

    return {
        "page_number": page_number,
        "record_type": record_type,
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }


# Extract airport taxes and fees
def extract_airport_taxes(table):

    table = normalize_table(table)

    expected_header = [
        "Tax Code",
        "Description",
        "From",
        "To",
        "Amount (Rs)",
        "Remark"
    ]

    if len(table) != 50:

        raise ValueError(
            "Unexpected airport tax table size"
        )

    if table[0] != expected_header:

        raise ValueError(
            "Unexpected airport tax table header"
        )

    # Identify visually verified UDF group
    udf_rows = table[1:44]

    udf_labels = {
        (row[0], row[1])
        for row in udf_rows
        if row[0] or row[1]
    }

    if udf_labels != {
        ("IN", "User Development Fee (UDF)")
    }:

        raise ValueError(
            "Unexpected UDF group structure"
        )

    records = []

    # Extract all 47 tax and fee records
    for index, row in enumerate(
        table[1:48],
        start=1
    ):

        if len(row) != 6:

            raise ValueError(
                f"Invalid tax row: {index}"
            )

        code, description, origin, destination, amount, remark = row

        # Restore merged UDF cells
        if index <= 43:

            code = "IN"
            description = "User Development Fee (UDF)"

        # Validate required fields
        if not all([
            code,
            description,
            origin,
            destination,
            amount
        ]):

            raise ValueError(
                f"Incomplete tax row: {index}"
            )

        if amount != "NA" and not re.fullmatch(
            r"\d+(?:,\d{3})*(?:\.\d+)?",
            amount
        ):

            raise ValueError(
                f"Invalid tax amount: {amount}"
            )

        records.append({
            **record_metadata(
                2,
                "airport_tax"
            ),
            "section_title": "Taxes/Fees/Charges",
            "tax_code": code,
            "description": description,
            "from": origin,
            "to": destination,
            "amount": amount,
            "currency": "INR",
            "remark": remark
        })

    # Preserve additional tax notes
    notes = []

    for row in table[48:]:

        text = normalize_text(
            " ".join(
                cell for cell in row if cell
            )
        )

        if text:

            notes.append({
                **record_metadata(
                    2,
                    "policy_note"
                ),
                "section_title": "Tax Remarks and Notes",
                "text": text
            })

    return records, notes


# Extract fuel surcharge records
def extract_fuel_surcharges(table):

    table = normalize_table(table)

    if len(table) != 8:

        raise ValueError(
            "Unexpected fuel surcharge table size"
        )

    if table[2] != [
        "Distance Band",
        "Fuel Surcharge YQ"
    ]:

        raise ValueError(
            "Unexpected fuel surcharge header"
        )

    records = []

    for row in table[3:]:

        if len(row) != 2:

            raise ValueError(
                "Invalid fuel surcharge row"
            )

        distance_band, amount = row

        match = re.fullmatch(
            r"INR\s+(\d+(?:,\d{3})*)",
            amount
        )

        if not distance_band or not match:

            raise ValueError(
                f"Invalid fuel surcharge: {row}"
            )

        records.append({
            **record_metadata(
                2,
                "fuel_surcharge"
            ),
            "section_title": "Fuel Surcharges (YQ)",
            "distance_band": distance_band,
            "amount": match.group(1),
            "currency": "INR",
            "applicability": (
                "Per passenger per sector"
            )
        })

    return records


# Extract fare brand policies
def extract_fare_brand_policies(table):

    table = normalize_table(table)

    if len(table) != 35:

        raise ValueError(
            "Unexpected fare policy table size"
        )

    # Validate table row structure
    for row in table[2:11]:

        if len(row) != 10:

            raise ValueError(
                "Unexpected fare policy columns"
            )

    expected_labels = {
        3: "Brand",
        4: "Baggage",
        5: "Change fee",
        7: "Cancellation Fee**",
        9: "Within No-show window: No Show+ Refund fee***",
        10: "Within No-show window: No Show+ Change fee"
    }

    for index, label in expected_labels.items():

        if table[index][0] != label:

            raise ValueError(
                f"Unexpected row label: "
                f"{table[index][0]}"
            )

    # Restore merged cabin headings
    cabins = []

    current_cabin = None

    for cell in table[2][1:]:

        if cell:

            current_cabin = cell

        if current_cabin is None:

            raise ValueError(
                "Missing cabin heading"
            )

        cabins.append(current_cabin)

    brands = table[3][1:]

    expected_combinations = [
        ("Economy", "Basic"),
        ("Economy", "Value"),
        ("Economy", "Classic"),
        ("Economy", "Flex"),
        ("Premium Economy", "Value"),
        ("Premium Economy", "Flex"),
        ("Business", "Value"),
        ("Business", "Flex"),
        ("First Class", "Flex")
    ]

    if list(zip(cabins, brands)) != expected_combinations:

        raise ValueError(
            "Unexpected cabin and fare brand combinations"
        )

    records = []

    for column in range(1, 10):

        baggage = table[4][column]

        # Preserve conditional change fees
        change_fee = [
            value
            for value in [
                table[5][column],
                table[6][column]
            ]
            if value
        ]

        # Preserve conditional cancellation fees
        cancellation_fee = [
            value
            for value in [
                table[7][column],
                table[8][column]
            ]
            if value
        ]

        no_show_refund = table[9][column]

        no_show_change = table[10][column]

        if not all([
            baggage,
            change_fee,
            cancellation_fee,
            no_show_refund,
            no_show_change
        ]):

            raise ValueError(
                f"Incomplete fare policy column: "
                f"{column}"
            )

        records.append({
            **record_metadata(
                7,
                "fare_brand_policy"
            ),
            "section_title": "Other Rules",
            "cabin_class": cabins[column - 1],
            "fare_brand": brands[column - 1],
            "baggage_allowance": baggage,
            "change_fee": change_fee,
            "cancellation_fee": cancellation_fee,
            "no_show_refund": no_show_refund,
            "no_show_change": no_show_change,
            "currency": "INR"
        })

    return records


# Extract additional policy notes
def extract_policy_notes(table):

    table = normalize_table(table)

    notes = []

    seen = set()

    # Preserve footnotes and additional rules
    for row in table[11:]:

        text = normalize_text(
            " ".join(
                cell for cell in row if cell
            )
        )

        if not text:

            continue

        # Avoid repeated standalone notes
        if text in seen:

            continue

        if any(
            text in existing
            for existing in seen
        ):

            continue

        seen.add(text)

        if text.startswith("NO SHOW IS"):

            title = "No-show Rules"

        elif text.startswith("(Penalty amount"):

            title = "GST and Penalty Rules"

        elif text.startswith("Note:"):

            title = "Additional Fee Conditions"

        elif "In cases of Flight Distruptions" in text:

            title = "Flight Disruption Rules"

        elif text.startswith("INFANT FARES"):

            title = "Infant Fares"

        else:

            title = "Additional Policy Notes"

        notes.append({
            **record_metadata(
                7,
                "policy_note"
            ),
            "section_title": title,
            "text": text
        })

    return notes


# Extract structured Air India tariff information
def extract_tariff_document(metadata):

    file_path = Path(metadata["file_path"])

    if not file_path.is_file():

        raise FileNotFoundError(file_path)

    actual_hash = calculate_file_hash(
        file_path
    )

    if actual_hash != metadata["file_hash"]:

        raise ValueError(
            "Original document hash mismatch"
        )

    with pdfplumber.open(file_path) as pdf:

        if len(pdf.pages) != 7:

            raise ValueError(
                "Unexpected total page count"
            )

        # Preserve document index and validity text
        page_one_text = (
            pdf.pages[0].extract_text(
                layout=False
            )
            or ""
        )

        # Extract page 2 tables
        page_two_tables = (
            pdf.pages[1].extract_tables()
        )

        if len(page_two_tables) != 2:

            raise ValueError(
                "Expected two tables on page 2"
            )

        airport_taxes, tax_notes = (
            extract_airport_taxes(
                page_two_tables[0]
            )
        )

        fuel_surcharges = (
            extract_fuel_surcharges(
                page_two_tables[1]
            )
        )

        # Extract page 7 policy table
        page_seven_tables = (
            pdf.pages[6].extract_tables()
        )

        if len(page_seven_tables) != 1:

            raise ValueError(
                "Expected one table on page 7"
            )

        fare_brand_policies = (
            extract_fare_brand_policies(
                page_seven_tables[0]
            )
        )

        policy_notes = extract_policy_notes(
            page_seven_tables[0]
        )

        # Preserve original policy page text
        raw_policy_pages = []

        for page_number in [2, 7]:

            raw_policy_pages.append({
                "page_number": page_number,
                "text": (
                    pdf.pages[
                        page_number - 1
                    ].extract_text(
                        layout=False,
                        x_tolerance=1,
                        y_tolerance=1
                    )
                    or ""
                ),
                "retrieval_eligible": False
            })

    # Extract updated date from policy notes
    combined_notes = " ".join(
        note["text"]
        for note in policy_notes
    )

    updated_match = re.search(
        r"Updated as on\s+"
        r"(\d{1,2}(?:ST|ND|RD|TH)?"
        r"\s+[A-Za-z]+\s+\d{4})",
        combined_notes,
        flags=re.IGNORECASE
    )

    updated_date = (
        updated_match.group(1)
        if updated_match
        else None
    )

    return {
        "document_id": metadata["document_id"],
        "filename": metadata["filename"],
        "airline": metadata["airline"],
        "category": metadata["category"],
        "file_path": str(file_path),
        "file_hash": actual_hash,
        "source_url": metadata.get("source_url"),
        "candidate_source_url": metadata.get(
            "candidate_source_url"
        ),
        "source_verification": metadata.get(
            "source_verification"
        ),
        "document_updated_date": updated_date,
        "total_pages": 7,
        "document_index_text": page_one_text,
        "included_policy_pages": [2, 7],
        "excluded_fare_pages": [3, 4, 5, 6],
        "static_fares_extracted": False,
        "static_fares_preserved_in_original_pdf": True,
        "airport_taxes": airport_taxes,
        "fuel_surcharges": fuel_surcharges,
        "fare_brand_policies": fare_brand_policies,
        "policy_notes": tax_notes + policy_notes,
        "raw_policy_pages": raw_policy_pages,
        "extraction_method": (
            "air_india_structured_tariff"
        ),
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }


# Validate extracted tariff records
def validate_tariff_data(data):

    tax_counts = Counter(
        record["tax_code"]
        for record in data["airport_taxes"]
    )

    fare_keys = [
        (
            record["cabin_class"],
            record["fare_brand"]
        )
        for record in data["fare_brand_policies"]
    ]

    notes_text = " ".join(
        note["text"]
        for note in data["policy_notes"]
    ).lower()

    # Validate fuel surcharge values
    fuel_values = [
        (
            record["distance_band"],
            record["amount"]
        )
        for record in data["fuel_surcharges"]
    ]

    expected_fuel_values = [
        ("Less than 500", "400"),
        ("501 - 1000", "600"),
        ("1001 - 1500", "850"),
        ("1501 - 2000", "1200"),
        ("2000+", "1200")
    ]

    # Validate visually inspected fare values
    expected_baggage = [
        "15 kgs", "15 kgs", "20 kgs",
        "25 kgs", "15 kgs", "25 kgs",
        "30 kgs", "40 kgs", "40 kgs"
    ]

    expected_change = [
        ["₹ 3,000"],
        ["₹ 3,000"],
        ["> 3 Days = ₹300", "within 3 Days = ₹1000"],
        ["₹ 250"],
        ["₹ 3,000"],
        ["₹ 250"],
        ["₹ 3,000"],
        ["Free"],
        ["Free"]
    ]

    expected_cancellation = [
        ["₹ 5,000"],
        ["₹ 5,000"],
        ["> 3 Days = ₹2500", "within 3 Days = ₹3500"],
        ["₹ 999"],
        ["₹ 5,000"],
        ["₹ 999"],
        ["₹ 7,500"],
        ["₹ 999"],
        ["Free"]
    ]

    # Ignore formatting spaces during fee comparison
    def compact_fees(fees):

        return [
            [
                re.sub(r"\s+", "", value)
                for value in values
            ]
            for values in fees
        ]

    policies = data["fare_brand_policies"]

    checks = {
        "total_pages": (
            data["total_pages"] == 7
        ),
        "airport_tax_count": (
            len(data["airport_taxes"]) == 47
        ),
        "tax_code_distribution": (
            tax_counts == Counter({
                "IN": 43,
                "WO": 1,
                "P2": 1,
                "YR": 2
            })
        ),
        "fuel_surcharge_count": (
            len(data["fuel_surcharges"]) == 5
        ),
        "fuel_surcharge_values": (
            fuel_values == expected_fuel_values
        ),
        "fare_brand_count": (
            len(policies) == 9
        ),
        "unique_fare_brands": (
            len(set(fare_keys)) == 9
        ),
        "baggage_values": (
            [
                record["baggage_allowance"]
                for record in policies
            ] == expected_baggage
        ),
        "change_fee_values": (
            compact_fees([
                record["change_fee"]
                for record in policies
            ])
            == compact_fees(expected_change)
        ),
        "cancellation_fee_values": (
            compact_fees([
                record["cancellation_fee"]
                for record in policies
            ])
            == compact_fees(expected_cancellation)
        ),
        "no_show_refund_values": all(
            record["no_show_refund"].lower()
            == "non refundable"
            for record in policies
        ),
        "no_show_change_values": all(
            record["no_show_change"].lower()
            == "not permitted"
            for record in policies
        ),
        "no_show_cutoff_preserved": (
            "02 hours before departure"
            in notes_text
        ),
        "gst_notes_preserved": (
            "18%" in notes_text
            and "5%" in notes_text
        ),
        "infant_fare_preserved": (
            "infant fares" in notes_text
        ),
        "refund_validity_preserved": (
            "two years" in notes_text
        ),
        "document_updated_date": (
            data["document_updated_date"]
            is not None
            and data[
                "document_updated_date"
            ].lower() == "01st december 2026"
        ),
        "static_fare_pages_excluded": (
            data["excluded_fare_pages"]
            == [3, 4, 5, 6]
            and not data["static_fares_extracted"]
        ),
        "retrieval_disabled": (
            data["retrieval_eligible"] is False
            and all(
                record["retrieval_eligible"] is False
                for key in [
                    "airport_taxes",
                    "fuel_surcharges",
                    "fare_brand_policies",
                    "policy_notes"
                ]
                for record in data[key]
            )
        )
    }

    data["validation_checks"] = checks

    data["structural_validation_status"] = (
        "PASS"
        if all(checks.values())
        else "FAIL"
    )

    return checks


# Run extraction and validation test
def main():

    metadata = find_tariff_metadata()

    data = extract_tariff_document(
        metadata
    )

    checks = validate_tariff_data(data)

    print("\n--- AIR INDIA TARIFF EXTRACTION ---")

    print("Filename:", data["filename"])

    print("Total pages:", data["total_pages"])

    print(
        "Document updated date:",
        data["document_updated_date"]
    )

    print(
        "Airport tax records:",
        len(data["airport_taxes"])
    )

    print(
        "Fuel surcharge records:",
        len(data["fuel_surcharges"])
    )

    print(
        "Fare brand policies:",
        len(data["fare_brand_policies"])
    )

    print(
        "Policy notes:",
        len(data["policy_notes"])
    )

    print(
        "Included policy pages:",
        data["included_policy_pages"]
    )

    print(
        "Excluded fare pages:",
        data["excluded_fare_pages"]
    )

    print(
        "Source verification:",
        data["source_verification"]
    )

    print("\n--- TAX CODE DISTRIBUTION ---")

    for code, count in Counter(
        record["tax_code"]
        for record in data["airport_taxes"]
    ).items():

        print(code, ":", count)

    print("\n--- FUEL SURCHARGES ---")

    for record in data["fuel_surcharges"]:

        print(
            record["distance_band"],
            "| INR",
            record["amount"]
        )

    print("\n--- FARE BRAND POLICIES ---")

    for record in data["fare_brand_policies"]:

        print(
            record["cabin_class"],
            "|",
            record["fare_brand"],
            "| Baggage:",
            record["baggage_allowance"],
            "| Change:",
            " / ".join(record["change_fee"]),
            "| Cancellation:",
            " / ".join(
                record["cancellation_fee"]
            )
        )

    print("\n--- POLICY NOTE SECTIONS ---")

    for note in data["policy_notes"]:

        print(
            "Page:",
            note["page_number"],
            "|",
            note["section_title"],
            "| Characters:",
            len(note["text"])
        )

    print("\n--- VALIDATION CHECKS ---")

    for name, passed in checks.items():

        print(
            name,
            ":",
            "PASS" if passed else "FAIL"
        )

    print(
        "\nChecks passed:",
        sum(checks.values()),
        "/",
        len(checks)
    )

    print(
        "Structural validation:",
        data["structural_validation_status"]
    )

    print(
        "Policy verification:",
        data["verification_status"]
    )

    print(
        "Retrieval eligible:",
        data["retrieval_eligible"]
    )

    print("No existing files were modified.")

    if not all(checks.values()):

        raise ValueError(
            "Structural validation failed"
        )


# Execute extraction test
if __name__ == "__main__":

    main()
