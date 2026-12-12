
import json
import re
from pathlib import Path
from collections import Counter

import pdfplumber

from backend.app.rag.config import METADATA_DIR


# Target tariff document
TARGET_FILENAME = "IndiGo_Tariff_Sheet_2026.pdf"


# Normalize extracted text
def normalize_line(line):

    line = line.replace("−", "-")
    line = line.replace("–", "-")
    line = line.replace("—", "-")

    return " ".join(line.split())


# Validate numeric values
def is_numeric(value):

    return bool(
        re.fullmatch(
            r"\d+(?:,\d{3})*(?:\.\d+)?",
            value
        )
    )


# Locate document metadata
def find_tariff_metadata():

    for metadata_file in METADATA_DIR.glob("*.json"):

        with open(
            metadata_file,
            "r",
            encoding="utf-8"
        ) as file:

            metadata = json.load(file)

        if (
            metadata["filename"] == TARGET_FILENAME
            and metadata["airline"] == "IndiGo"
        ):

            return metadata

    raise FileNotFoundError(
        f"Metadata not found for {TARGET_FILENAME}"
    )


# Extract fare records
def extract_fare_rows(
    lines,
    page_number,
    section_title
):

    records = []
    rejected = []

    # Identify the fare table header
    header = next(
        (
            line for line in lines
            if "Route v.v." in line
            and "Fare-1" in line
        ),
        None
    )

    if header is None:

        return records, rejected

    # Identify available columns
    has_distance = "Distance" in header

    fare_columns = re.findall(
        r"Fare-\d+",
        header
    )

    expected_values = len(fare_columns)

    if has_distance:

        expected_values += 1

    # Extract minimum and maximum fare rows
    for line in lines:

        if not re.search(
            r"\b(Maximum|Minimum)\b",
            line
        ):

            continue

        match = re.fullmatch(
            r"(.+?)\s+(Maximum|Minimum)\s+(.+)",
            line
        )

        if not match:

            rejected.append(line)
            continue

        route = match.group(1).strip()
        fare_type = match.group(2)
        values = match.group(3).split()

        # Validate column count
        if len(values) != expected_values:

            rejected.append(line)
            continue

        # Validate fare values
        if not all(
            is_numeric(value) or value == "NA"
            for value in values
        ):

            rejected.append(line)
            continue

        distance = None

        # Extract distance when available
        if has_distance:

            distance = values[0]
            values = values[1:]

            if not is_numeric(distance):

                rejected.append(line)
                continue

        # Create structured fare record
        record = {
            "page_number": page_number,
            "section_title": section_title,
            "route": route,
            "fare_type": fare_type,
            "distance": distance,
            "fares": dict(
                zip(fare_columns, values)
            ),
            "record_type": "published_tariff",
            "is_live_price": False,
            "verification_status": "PENDING",
            "retrieval_eligible": False
        }

        records.append(record)

    return records, rejected


# Extract numbered policy notes
def extract_policy_notes(lines, page_number):

    records = []
    current_note = None

    for line in lines:

        if line.lower() == "note:":

            continue

        match = re.match(
            r"^(\d+):\s*(.*)",
            line
        )

        # Start a new numbered policy note
        if match:

            if current_note:

                records.append(current_note)

            current_note = {
                "page_number": page_number,
                "section_title": "Tariff Policy Notes",
                "note_number": int(match.group(1)),
                "text": match.group(2),
                "record_type": "policy_note",
                "verification_status": "PENDING",
                "retrieval_eligible": False
            }

        # Preserve continuation lines
        elif current_note:

            current_note["text"] += "\n" + line

    # Save the final note
    if current_note:

        records.append(current_note)

    return records


# Extract airport-specific taxes
def extract_airport_taxes(lines, page_number):

    records = []
    rejected = []

    for line in lines:

        # Remove the table heading
        line = line.replace(
            "Taxes: Table 1",
            ""
        ).strip()

        if not line:

            continue

        if line == "Station ASF PHF UDF RCF PSF GST":

            continue

        values = line.split()

        # Validate airport code and tax columns
        if (
            len(values) == 7
            and re.fullmatch(
                r"[A-Z]{3}",
                values[0]
            )
            and all(
                is_numeric(value)
                for value in values[1:6]
            )
            and re.fullmatch(
                r"\d+(?:\.\d+)?%",
                values[6]
            )
        ):

            record = {
                "page_number": page_number,
                "section_title": "Taxes: Table 1",
                "station": values[0],
                "ASF": values[1],
                "PHF": values[2],
                "UDF": values[3],
                "RCF": values[4],
                "PSF": values[5],
                "GST": values[6],
                "record_type": "airport_tax",
                "verification_status": "PENDING",
                "retrieval_eligible": False
            }

            records.append(record)

        else:

            rejected.append(line)

    return records, rejected


# Extract distance-based fuel charges
def extract_fuel_charges(lines, page_number):

    records = []
    rejected = []

    for line in lines:

        if line in [
            "Taxes: Table 2",
            "Routes YQ"
        ]:

            continue

        match = re.fullmatch(
            r"((?:Above\s+[\d,]+|[\d,]+\s*-\s*[\d,]+)\s+kms)\s+(\d+(?:\.\d+)?)",
            line
        )

        if match:

            record = {
                "page_number": page_number,
                "section_title": "Taxes: Table 2",
                "distance_range": match.group(1),
                "YQ": match.group(2),
                "record_type": "fuel_charge",
                "verification_status": "PENDING",
                "retrieval_eligible": False
            }

            records.append(record)

        else:

            rejected.append(line)

    return records, rejected


# Identify fare section headings
def find_section_title(lines):

    for line in lines:

        if (
            "FARES" in line.upper()
            and "Route v.v." not in line
            and len(line) < 150
            and line == line.upper()
        ):

            return line

    return None


# Extract the complete IndiGo tariff document
def extract_tariff_document(metadata):

    pdf_path = Path(metadata["file_path"])

    if not pdf_path.is_file():

        raise FileNotFoundError(
            f"PDF not found: {pdf_path}"
        )

    result = {
        "document_id": metadata["document_id"],
        "filename": metadata["filename"],
        "airline": metadata["airline"],
        "category": metadata["category"],
        "file_path": str(pdf_path),
        "file_hash": metadata["file_hash"],
        "source_url": metadata.get("source_url"),
        "candidate_source_url": metadata.get(
            "candidate_source_url"
        ),
        "source_verification": metadata.get(
            "source_verification"
        ),
        "total_pages": 0,
        "fare_records": [],
        "policy_notes": [],
        "airport_taxes": [],
        "fuel_charges": [],
        "page_sections": [],
        "rejected_rows": [],
        "unclassified_pages": [],
        "errors": [],
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }

    current_section = None

    # Open the original PDF
    with pdfplumber.open(pdf_path) as pdf:

        result["total_pages"] = len(pdf.pages)

        for page_number, page in enumerate(
            pdf.pages,
            start=1
        ):

            try:

                # Extract text with visual alignment
                text = page.extract_text(
                    layout=True
                ) or ""

                lines = [
                    normalize_line(line)
                    for line in text.splitlines()
                    if line.strip()
                ]

                normalized_text = "\n".join(lines)

                records = []
                rejected = []

                # Identify fare table pages
                if any(
                    "Route v.v." in line
                    and "Fare-1" in line
                    for line in lines
                ):

                    page_type = "FARE_TABLE"

                    section_title = find_section_title(
                        lines
                    )

                    if section_title:

                        current_section = section_title

                    records, rejected = extract_fare_rows(
                        lines,
                        page_number,
                        current_section
                    )

                    result["fare_records"].extend(
                        records
                    )

                # Identify airport tax pages
                elif "Taxes: Table 1" in normalized_text:

                    page_type = "AIRPORT_TAX"

                    records, rejected = (
                        extract_airport_taxes(
                            lines,
                            page_number
                        )
                    )

                    result["airport_taxes"].extend(
                        records
                    )

                # Identify fuel charge pages
                elif "Taxes: Table 2" in normalized_text:

                    page_type = "FUEL_CHARGE"

                    records, rejected = (
                        extract_fuel_charges(
                            lines,
                            page_number
                        )
                    )

                    result["fuel_charges"].extend(
                        records
                    )

                # Identify numbered policy notes
                elif any(
                    line.lower() == "note:"
                    for line in lines
                ):

                    page_type = "POLICY_NOTES"

                    records = extract_policy_notes(
                        lines,
                        page_number
                    )

                    result["policy_notes"].extend(
                        records
                    )

                # Preserve unclassified pages
                else:

                    page_type = "UNCLASSIFIED"

                    result["unclassified_pages"].append(
                        page_number
                    )

                # Preserve original extracted page content
                result["page_sections"].append({
                    "page_number": page_number,
                    "page_type": page_type,
                    "section_title": (
                        current_section
                        if page_type == "FARE_TABLE"
                        else None
                    ),
                    "text": normalized_text,
                    "record_count": len(records),
                    "retrieval_eligible": False
                })

                # Preserve rejected rows for inspection
                for row in rejected:

                    result["rejected_rows"].append({
                        "page_number": page_number,
                        "text": row
                    })

                print(
                    f"Page {page_number}: "
                    f"{page_type} | "
                    f"Records: {len(records)} | "
                    f"Rejected: {len(rejected)}"
                )

            except Exception as error:

                result["errors"].append({
                    "page_number": page_number,
                    "error": str(error)
                })

                print(
                    f"Page {page_number} error:",
                    error
                )

            finally:

                page.close()

    return result


# Validate extracted records
def validate_tariff_data(result):

    fare_records = result["fare_records"]
    airport_taxes = result["airport_taxes"]
    policy_notes = result["policy_notes"]
    fuel_charges = result["fuel_charges"]

    # Count fare records by section
    section_counts = Counter(
        record["section_title"]
        for record in fare_records
    )

    # Detect repeated airport codes
    airport_counts = Counter(
        record["station"]
        for record in airport_taxes
    )

    duplicate_airports = [
        station
        for station, count in airport_counts.items()
        if count > 1
    ]

    # Detect repeated fare record keys
    fare_keys = Counter(
        (
            record["section_title"],
            record["route"],
            record["fare_type"],
            record["distance"]
        )
        for record in fare_records
    )

    repeated_fare_keys = [
        key
        for key, count in fare_keys.items()
        if count > 1
    ]

    # Check numbered policy note sequence
    note_numbers = [
        record["note_number"]
        for record in policy_notes
    ]

    expected_notes = list(range(1, 19))

    # Count fare records without section headings
    missing_section_titles = sum(
        record["section_title"] is None
        for record in fare_records
    )

    # Display extraction summary
    print("\n--- TARIFF EXTRACTION SUMMARY ---")

    print("Total PDF pages:", result["total_pages"])
    print("Processed pages:", len(result["page_sections"]))
    print("Fare records:", len(fare_records))
    print("Policy notes:", len(policy_notes))
    print("Airport tax records:", len(airport_taxes))
    print("Fuel charge records:", len(fuel_charges))
    print("Rejected rows:", len(result["rejected_rows"]))
    print("Errors:", len(result["errors"]))

    print(
        "Unclassified pages:",
        result["unclassified_pages"]
    )

    print(
        "Duplicate airport codes:",
        len(duplicate_airports)
    )

    print(
        "Repeated fare keys:",
        len(repeated_fare_keys)
    )

    print(
        "Missing section titles:",
        missing_section_titles
    )

    print(
        "Policy note sequence correct:",
        note_numbers == expected_notes
    )

    print("\n--- FARE SECTION COUNTS ---")

    for section, count in section_counts.items():

        print(section, ":", count)

    # Preview repeated fare keys
    if repeated_fare_keys:

        print("\nRepeated fare key samples:")

        for key in repeated_fare_keys[:5]:

            print(key)

    # Compare against previous audit counts
    checks = {
        "page_count": result["total_pages"] == 84,
        "processed_pages": len(
            result["page_sections"]
        ) == 84,
        "fare_count": len(fare_records) == 11824,
        "policy_count": len(policy_notes) == 18,
        "airport_tax_count": len(airport_taxes) == 102,
        "fuel_charge_count": len(fuel_charges) == 5,
        "no_rejected_rows": not result["rejected_rows"],
        "no_errors": not result["errors"],
        "no_unclassified_pages": not result[
            "unclassified_pages"
        ],
        "no_duplicate_airports": not duplicate_airports,
        "policy_sequence": note_numbers == expected_notes,
        "section_titles_present": missing_section_titles == 0
    }

    print("\n--- VALIDATION CHECKS ---")

    for check, passed in checks.items():

        print(
            check,
            ":",
            "PASS" if passed else "REVIEW REQUIRED"
        )

    print(
        "\nStructural validation:",
        "PASS" if all(checks.values())
        else "REVIEW REQUIRED"
    )

    print(
        "Repeated fare keys require review:",
        bool(repeated_fare_keys)
    )

    print("Policy verification: PENDING")
    print("Retrieval eligible: False")

    return checks


# Run independent extraction test
if __name__ == "__main__":

    metadata = find_tariff_metadata()

    print("Document:", metadata["filename"])
    print("Source URL:", metadata.get("source_url"))

    result = extract_tariff_document(metadata)

    validate_tariff_data(result)

    print("\nTest completed.")
    print("No existing files were modified.")
