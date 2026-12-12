
import json
import re
from pathlib import Path

import pdfplumber

from backend.app.rag.config import METADATA_DIR


# Document selected for testing
TARGET_FILENAME = "IndiGo_Tariff_Sheet_2026.pdf"

# Sample pages
SAMPLE_PAGES = [1, 2, 3, 42, 84]


# Locate the original PDF
def find_pdf_path():

    for metadata_file in METADATA_DIR.glob("*.json"):

        with open(
            metadata_file,
            "r",
            encoding="utf-8"
        ) as file:

            metadata = json.load(file)

        if metadata["filename"] == TARGET_FILENAME:

            pdf_path = Path(metadata["file_path"])

            if not pdf_path.is_file():

                raise FileNotFoundError(
                    f"PDF not found: {pdf_path}"
                )

            return pdf_path

    raise FileNotFoundError(
        f"Metadata not found: {TARGET_FILENAME}"
    )


# Normalize spaces and dash characters
def normalize_line(line):

    line = line.replace("−", "-")
    line = line.replace("–", "-")
    line = line.replace("—", "-")

    return " ".join(line.split())


# Extract structured fare rows
def parse_fare_rows(text, page_number):

    rows = []
    invalid_rows = []

    lines = [
        normalize_line(line)
        for line in text.splitlines()
        if line.strip()
    ]

    # Identify the table header
    header = next(
        (
            line for line in lines
            if "Route v.v." in line
            and "Fare-1" in line
        ),
        None
    )

    if header is None:

        return rows, invalid_rows, None

    # Identify available columns
    has_distance = "Distance" in header

    fare_columns = re.findall(
        r"Fare-\d+",
        header
    )

    expected_values = len(fare_columns)

    if has_distance:

        expected_values += 1

    print("Distance column:", has_distance)
    print("Fare columns:", len(fare_columns))

    # Parse minimum and maximum fare rows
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

            invalid_rows.append(line)
            continue

        route = match.group(1).strip()
        fare_type = match.group(2)
        values = match.group(3).split()

        # Validate the number of values
        if len(values) != expected_values:

            invalid_rows.append(line)
            continue

        # Validate numeric and NA values
        if not all(
            re.fullmatch(
                r"(?:\d+(?:,\d{3})*(?:\.\d+)?|NA)",
                value
            )
            for value in values
        ):

            invalid_rows.append(line)
            continue

        # Create structured row
        row = {
            "page_number": page_number,
            "route": route,
            "fare_type": fare_type,
            "distance": None
        }

        if has_distance:

            row["distance"] = values[0]
            values = values[1:]

        # Map fare columns to corresponding values
        for column, value in zip(
            fare_columns,
            values
        ):

            row[column] = value

        rows.append(row)

    return rows, invalid_rows, header


# Test layout-based extraction
def test_pdf_tables():

    pdf_path = find_pdf_path()

    print("PDF filename:", pdf_path.name)
    print("Extraction method: Layout-based row parsing")

    total_valid_rows = 0
    total_invalid_rows = 0
    fare_pages = 0
    other_pages = 0
    errors = []

    # Open the PDF
    with pdfplumber.open(pdf_path) as pdf:

        print("Total PDF pages:", len(pdf.pages))

        for page_number in SAMPLE_PAGES:

            print(f"\n--- PAGE {page_number} ---")

            try:

                page = pdf.pages[page_number - 1]

                # Preserve visual text alignment
                text = page.extract_text(
                    layout=True
                ) or ""

                rows, invalid_rows, header = (
                    parse_fare_rows(
                        text,
                        page_number
                    )
                )

                # Inspect pages with different structures
                if header is None:

                    other_pages += 1

                    print("Fare table header not found")
                    print("Non-empty layout text:")

                    for line in text.splitlines():

                        if line.strip():

                            print(normalize_line(line))

                    continue

                fare_pages += 1

                total_valid_rows += len(rows)
                total_invalid_rows += len(invalid_rows)

                print("Valid fare rows:", len(rows))
                print("Invalid fare rows:", len(invalid_rows))

                # Display two complete structured rows
                print("\nSample structured rows:")

                for row in rows[:2]:

                    print(
                        json.dumps(
                            row,
                            indent=4,
                            ensure_ascii=False
                        )
                    )

                # Display rejected rows
                if invalid_rows:

                    print("\nInvalid row samples:")

                    for row in invalid_rows[:3]:

                        print(row)

            except Exception as error:

                errors.append({
                    "page": page_number,
                    "error": str(error)
                })

                print("Error:", error)

            finally:

                if 1 <= page_number <= len(pdf.pages):

                    pdf.pages[page_number - 1].close()

    # Display final testing summary
    print("\n--- LAYOUT EXTRACTION SUMMARY ---")

    print("Sample pages:", len(SAMPLE_PAGES))
    print("Fare table pages:", fare_pages)
    print("Other structure pages:", other_pages)
    print("Valid fare rows:", total_valid_rows)
    print("Invalid fare rows:", total_invalid_rows)
    print("Errors:", len(errors))

    for error in errors:

        print(error)


# Run layout-based extraction test
if __name__ == "__main__":

    test_pdf_tables()
