
import json
import re
import hashlib
from pathlib import Path
from collections import Counter

import pdfplumber

from backend.app.rag.config import DATA_DIR, METADATA_DIR


# Fly91 tariff configuration
TARGET_FILENAME = "Fly91_Tariff_Sheet.pdf"

STRUCTURED_DIR = (
    DATA_DIR / "structured_tariffs" / "Fly91"
)

EFFECTIVE_DATE = "2026-12-01"

DOCUMENT_NUMBER = "FLY91/SRM/FF/2026/87"

TAX_FIELDS = [
    "phf", "udf", "asf", "psf", "rcf", "aat"
]

POLICY_TITLES = {
    1: "Additional Taxes and Charges",
    2: "Cancellation and Rescheduling Penalties",
    3: "Cancellation Charge Limit",
    4: "Change and Cancellation Cutoff",
    5: "No Show Refund Rules",
    6: "Gate No Show Refund Rules",
    7: "Online Convenience Fee",
    8: "Infant Fee",
    9: "RCS and SRCS Tax Rules",
    10: "Fare Change Disclaimer",
    11: "Applicable Terms and Conditions"
}


# Normalize extracted text
def normalize_text(value):

    if value is None:
        return None

    value = " ".join(value.split())

    return value if value else None


# Normalize numeric fare amounts
def normalize_amount(value):

    if value is None or not value.strip():
        return None

    cleaned = re.sub(r"[\s,]", "", value)

    if not cleaned.isdigit():
        raise ValueError(f"Invalid numeric amount: {value}")

    return int(cleaned)


# Calculate original document hash
def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for block in iter(
            lambda: file.read(65536), b""
        ):

            sha256.update(block)

    return sha256.hexdigest()


# Locate Fly91 tariff metadata
def find_tariff_metadata():

    matches = []

    for metadata_file in METADATA_DIR.glob("*.json"):

        metadata = json.loads(
            metadata_file.read_text(encoding="utf-8")
        )

        if (
            metadata.get("filename") == TARGET_FILENAME
            and metadata.get("airline") == "Fly91"
            and metadata.get("category") == "cancellation_refund"
        ):

            matches.append(metadata)

    if len(matches) != 1:

        raise ValueError(
            f"Expected one Fly91 tariff document, "
            f"found {len(matches)}"
        )

    return matches[0]


# Create common record metadata
def record_metadata(page_number, record_type):

    return {
        "page_number": page_number,
        "record_type": record_type,
        "effective_from": EFFECTIVE_DATE,
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }


# Extract static fare records
def extract_static_fares(page1_tables, page2_tables):

    expected_header = [
        "From",
        "To",
        "Routes",
        "Stops",
        "Fuel Surcharge (YQ)"
    ] + [
        f"Fare {index}"
        for index in range(1, 23)
    ]

    actual_header = [
        normalize_text(value)
        for value in page1_tables[1][0]
    ]

    if actual_header != expected_header:
        raise ValueError("Unexpected static fare header")

    fare_tables = [
        (1, page1_tables[1][1:]),
        (2, page2_tables[0])
    ]

    records = []

    for page_number, rows in fare_tables:

        for row_number, row in enumerate(
            rows, start=1
        ):

            if len(row) != 27:

                raise ValueError(
                    f"Invalid fare row on page "
                    f"{page_number}, row {row_number}"
                )

            if not row[0] or not row[1]:
                raise ValueError("Missing origin or destination")

            fares = {
                f"fare_{index}": normalize_amount(value)
                for index, value in enumerate(
                    row[5:], start=1
                )
            }

            record = {
                **record_metadata(
                    page_number, "static_fare"
                ),
                "section_title": "Base Fares - December 2026",
                "row_number": row_number,
                "from": normalize_text(row[0]),
                "to": normalize_text(row[1]),
                "route": normalize_text(row[2]) or "",
                "stops": normalize_amount(row[3]),
                "fuel_surcharge": normalize_amount(row[4]),
                "fares": fares,
                "currency": "INR",
                "is_live_price": False,
                "raw_row": row
            }

            records.append(record)

    return records


# Extract airport tax records
def extract_airport_taxes(table):

    expected_header = [
        "Ex.Station",
        "PHF",
        "UDF",
        "ASF",
        "PSF",
        "RCF",
        "AAT",
        "GST"
    ]

    if table[0] != expected_header:
        raise ValueError("Unexpected airport tax header")

    records = []

    for row in table[1:]:

        if len(row) != 8:
            raise ValueError("Invalid airport tax row")

        record = {
            **record_metadata(2, "airport_tax"),
            "section_title": "Taxes, Fees and Charges",
            "station": normalize_text(row[0]),
            "phf": normalize_text(row[1]),
            "udf": normalize_text(row[2]),
            "asf": normalize_text(row[3]),
            "psf": normalize_text(row[4]),
            "rcf": normalize_text(row[5]),
            "aat": normalize_text(row[6]),
            "gst": normalize_text(row[7]),
            "currency": "INR",
            "raw_row": row
        }

        records.append(record)

    return records


# Extract ancillary charge records
def extract_ancillary_charges(table):

    if table[0] != ["Ex.Station", "Amount (Rs)"]:

        raise ValueError(
            "Unexpected ancillary charge header"
        )

    records = []

    for row in table[1:]:

        if len(row) != 2:
            raise ValueError("Invalid ancillary charge row")

        record = {
            **record_metadata(2, "ancillary_charge"),
            "section_title": "Ancillary Charges",
            "service": normalize_text(row[0]),
            "amount": normalize_text(row[1]),
            "currency": "INR",
            "raw_row": row
        }

        records.append(record)

    return records


# Extract numbered policy notes
def extract_policy_notes(page_text):

    note_match = re.search(
        r"(?ms)^\s*Note:\s*(.*?)^\s*Table-2\s*$",
        page_text
    )

    if not note_match:
        raise ValueError("Policy notes section not found")

    raw_notes = note_match.group(1).strip()

    pattern = r"(?m)^\s*(\d{1,2})[.:]\s*"

    matches = list(
        re.finditer(pattern, raw_notes)
    )

    records = []

    for index, match in enumerate(matches):

        note_number = int(match.group(1))

        start = match.end()

        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(raw_notes)
        )

        original_text = raw_notes[start:end].strip()

        # Correct known document-specific CID encoding
        corrected_text = original_text.replace(
            "(cid:415)", "ti"
        )

        corrected_text = corrected_text.replace(
            "\u2212", "-"
        )

        corrected_text = "\n".join(
            " ".join(line.split())
            for line in corrected_text.splitlines()
            if line.strip()
        )

        record = {
            **record_metadata(2, "policy_note"),
            "note_number": note_number,
            "section_title": POLICY_TITLES.get(
                note_number,
                f"Policy Note {note_number}"
            ),
            "text": corrected_text,
            "raw_text": original_text
        }

        records.append(record)

    return records


# Extract complete Fly91 tariff document
def extract_tariff_document(metadata):

    file_path = Path(metadata["file_path"])

    if not file_path.is_file():
        raise FileNotFoundError(file_path)

    original_hash = calculate_file_hash(file_path)

    if original_hash != metadata["file_hash"]:
        raise ValueError("Original PDF hash mismatch")

    with pdfplumber.open(file_path) as pdf:

        if len(pdf.pages) != 2:
            raise ValueError("Unexpected PDF page count")

        page1_text = pdf.pages[0].extract_text() or ""

        page2_text = pdf.pages[1].extract_text() or ""

        page1_tables = pdf.pages[0].extract_tables()

        page2_tables = pdf.pages[1].extract_tables()

        if len(page1_tables) != 2:
            raise ValueError("Unexpected Page 1 table count")

        if len(page2_tables) != 3:
            raise ValueError("Unexpected Page 2 table count")

        # Verify document identity and effective date
        for text in [page1_text, page2_text]:

            if DOCUMENT_NUMBER not in text:
                raise ValueError("Document number mismatch")

            if "Effective Date: 01-December-2026" not in text:
                raise ValueError("Effective date mismatch")

        static_fares = extract_static_fares(
            page1_tables,
            page2_tables
        )

        airport_taxes = extract_airport_taxes(
            page2_tables[1]
        )

        ancillary_charges = extract_ancillary_charges(
            page2_tables[2]
        )

        policy_notes = extract_policy_notes(
            page2_text
        )

    # Preserve extracted source data
    result = {
        "document_id": metadata["document_id"],
        "filename": metadata["filename"],
        "airline": metadata["airline"],
        "category": metadata["category"],
        "file_path": metadata["file_path"],
        "file_hash": original_hash,
        "source_url": metadata.get("source_url"),
        "candidate_source_url": metadata.get(
            "candidate_source_url"
        ),
        "source_verification": metadata.get(
            "source_verification"
        ),
        "document_number": DOCUMENT_NUMBER,
        "effective_from": EFFECTIVE_DATE,
        "document_updated_date": None,
        "total_pages": 2,
        "included_policy_pages": [2],
        "excluded_static_fare_pages": [1],
        "mixed_content_pages": [2],
        "static_fare_source_pages": [1, 2],
        "static_fares_preserved_in_original_pdf": True,
        "static_fares_included_in_rag": False,
        "static_fares": static_fares,
        "airport_taxes": airport_taxes,
        "ancillary_charges": ancillary_charges,
        "policy_notes": policy_notes,
        "raw_policy_pages": [
            {
                "page_number": 2,
                "text": page2_text
            }
        ],
        "extraction_method": "fly91_structured_tariff",
        "structural_validation_status": "PENDING",
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }

    return result


# Validate complete structured tariff data
def validate_tariff_data(data):

    fares = data["static_fares"]

    taxes = data["airport_taxes"]

    charges = data["ancillary_charges"]

    notes = data["policy_notes"]

    all_records = fares + taxes + charges + notes

    page_counts = Counter(
        record["page_number"]
        for record in fares
    )

    populated_fares = sum(
        value is not None
        for record in fares
        for value in record["fares"].values()
    )

    empty_fares = sum(
        value is None
        for record in fares
        for value in record["fares"].values()
    )

    route_keys = [
        (
            record["from"],
            record["to"],
            record["route"],
            record["stops"]
        )
        for record in fares
    ]

    tax_lookup = {
        record["station"]: record
        for record in taxes
    }

    charge_lookup = {
        record["service"]: record["amount"]
        for record in charges
    }

    note_lookup = {
        record["note_number"]: record["text"]
        for record in notes
    }

    expected_charges = {
        "Smart Ticket": "1991",
        "Beverage": "150-400",
        "Snacks": "150-400",
        "Premium Seat": "500-1000",
        "Extra Baggage": "1000-3000",
        "Unaccompanied Minor": "5000",
        "Pet": "5000",
        "Wheel chair": "NIL"
    }

    original_cid_count = sum(
        record["raw_text"].count("(cid:415)")
        for record in notes
    )

    remaining_cid_count = sum(
        len(
            re.findall(
                r"\(cid:\d+\)",
                record["text"]
            )
        )
        for record in notes
    )

    checks = {

        "original_pdf_hash": (
            calculate_file_hash(Path(data["file_path"]))
            == data["file_hash"]
        ),

        "total_pages": data["total_pages"] == 2,

        "document_number": (
            data["document_number"] == DOCUMENT_NUMBER
        ),

        "effective_date": (
            data["effective_from"] == EFFECTIVE_DATE
        ),

        "page1_fare_count": page_counts[1] == 47,

        "page2_fare_count": page_counts[2] == 7,

        "total_static_fare_count": len(fares) == 54,

        "fare_column_count": all(
            len(record["fares"]) == 22
            for record in fares
        ),

        "populated_fare_cells": populated_fares == 1124,

        "empty_fare_cells": empty_fares == 64,

        "total_fare_cells": (
            populated_fares + empty_fares == 1188
        ),

        "unique_route_identities": (
            len(route_keys) == len(set(route_keys))
        ),

        "numeric_fare_values": all(
            value is None
            or (
                type(value) is int
                and value >= 0
            )
            for record in fares
            for value in record["fares"].values()
        ),

        "static_fares_not_live": all(
            record["is_live_price"] is False
            for record in fares
        ),

        "airport_tax_count": len(taxes) == 13,

        "unique_airport_stations": len(tax_lookup) == 13,

        "gst_values": all(
            record["gst"] == "5%"
            for record in taxes
        ),

        "tax_amount_formats": all(
            record[field] is None
            or record[field] == "-"
            or re.fullmatch(
                r"\d+", record[field]
            ) is not None
            for record in taxes
            for field in TAX_FIELDS
        ),

        "navi_mumbai_blanks_preserved": all(
            tax_lookup["Navi Mumbai (NMI)"][field] is None
            for field in ["psf", "rcf", "aat"]
        ),

        "jalgaon_dashes_preserved": all(
            tax_lookup["Jalgaon"][field] == "-"
            for field in TAX_FIELDS
        ),

        "cochin_udf": (
            tax_lookup["Cochin"]["udf"] == "319"
        ),

        "goa_udf": (
            tax_lookup["Goa (North-MOPA)"]["udf"] == "1074"
        ),

        "hyderabad_aat": (
            tax_lookup["Hyderabad"]["aat"] == "260"
        ),

        "ancillary_charge_count": len(charges) == 8,

        "unique_ancillary_services": len(charge_lookup) == 8,

        "ancillary_charge_values": (
            charge_lookup == expected_charges
        ),

        "policy_note_count": len(notes) == 11,

        "policy_note_sequence": [
            record["note_number"]
            for record in notes
        ] == list(range(1, 12)),

        "non_empty_policy_notes": all(
            record["text"].strip() != ""
            for record in notes
        ),

        "cid_corrections": original_cid_count == 5,

        "remaining_cid_errors": remaining_cid_count == 0,

        "cancellation_charges": (
            "3,800" in note_lookup[2]
            and "4,500" in note_lookup[2]
            and "24" in note_lookup[2]
            and "2hrs" in note_lookup[2]
        ),

        "rescheduling_charge": (
            "3,400" in note_lookup[2]
            and "Rescheduling/Modification" in note_lookup[2]
        ),

        "cancellation_charge_limit": (
            "base fare" in note_lookup[3].lower()
        ),

        "change_cancellation_cutoff": (
            "2 hours" in note_lookup[4]
        ),

        "no_show_refund": (
            "Only the Airport Fees will be refunded"
            in note_lookup[5]
        ),

        "gate_no_show_refund": (
            "Only the Airport Fees will be refunded"
            in note_lookup[6]
        ),

        "convenience_fee": (
            "299" in note_lookup[7]
            and "per passenger per sector" in note_lookup[7]
        ),

        "infant_fee": "2250" in note_lookup[8],

        "rcs_srcs_rules": (
            "RCS" in note_lookup[9]
            and "SRCS" in note_lookup[9]
            and "GST" in note_lookup[9]
        ),

        "fare_disclaimer": (
            "without prior notice" in note_lookup[10]
        ),

        "official_website": (
            "https://fly91.in" in note_lookup[11]
        ),

        "raw_policy_text_preserved": all(
            record["raw_text"].strip() != ""
            for record in notes
        ),

        "raw_table_rows_preserved": all(
            bool(record["raw_row"])
            for record in fares + taxes + charges
        ),

        "policy_page_numbers": all(
            record["page_number"] == 2
            for record in taxes + charges + notes
        ),

        "included_policy_pages": (
            data["included_policy_pages"] == [2]
        ),

        "excluded_static_fare_pages": (
            data["excluded_static_fare_pages"] == [1]
        ),

        "mixed_content_pages": (
            data["mixed_content_pages"] == [2]
        ),

        "static_fares_excluded_from_rag": (
            data["static_fares_included_in_rag"] is False
        ),

        "record_effective_dates": all(
            record["effective_from"] == EFFECTIVE_DATE
            for record in all_records
        ),

        "total_structured_records": len(all_records) == 86,

        "total_policy_records": (
            len(taxes + charges + notes) == 32
        ),

        "verification_pending": (
            data["verification_status"] == "PENDING"
            and all(
                record["verification_status"] == "PENDING"
                for record in all_records
            )
        ),

        "retrieval_disabled": (
            data["retrieval_eligible"] is False
            and all(
                record["retrieval_eligible"] is False
                for record in all_records
            )
        )
    }

    return checks


# Run extraction and validation without saving
def main():

    metadata = find_tariff_metadata()

    data = extract_tariff_document(metadata)

    checks = validate_tariff_data(data)

    passed = all(checks.values())

    data["validation_checks"] = checks

    data["structural_validation_status"] = (
        "PASS" if passed else "FAIL"
    )

    print("\n--- FLY91 DOCUMENT DETAILS ---")
    print("Filename:", data["filename"])
    print("Document number:", data["document_number"])
    print("Effective date:", data["effective_from"])
    print("Total pages:", data["total_pages"])

    print("\n--- VALIDATION CHECKS ---")

    for name, status in checks.items():

        print(
            f"{name}: "
            f"{'PASS' if status else 'FAIL'}"
        )

    print("\n--- FLY91 EXTRACTION SUMMARY ---")

    print(
        "Static fare records:",
        len(data["static_fares"])
    )

    print(
        "Airport tax records:",
        len(data["airport_taxes"])
    )

    print(
        "Ancillary charge records:",
        len(data["ancillary_charges"])
    )

    print(
        "Policy notes:",
        len(data["policy_notes"])
    )

    print(
        "Total structured records:",
        len(data["static_fares"])
        + len(data["airport_taxes"])
        + len(data["ancillary_charges"])
        + len(data["policy_notes"])
    )

    print(
        "Total policy records:",
        len(data["airport_taxes"])
        + len(data["ancillary_charges"])
        + len(data["policy_notes"])
    )

    print("Total checks:", len(checks))

    print("Passed:", sum(checks.values()))

    print("Failed:", len(checks) - sum(checks.values()))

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

    print("No JSON files saved.")

    if not passed:
        raise ValueError("Fly91 structural validation failed")


if __name__ == "__main__":
    main()
