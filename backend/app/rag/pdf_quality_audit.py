
import json
import re
from pathlib import Path
from collections import Counter

import pdfplumber

from pypdf import PdfReader

from backend.app.rag.config import METADATA_DIR


# Normalize text for comparison
def normalize_text(text):

    return re.sub(
        r"\s+",
        " ",
        text or ""
    ).strip()


# Identify possible fragmented words
def count_fragmented_words(text):

    return len(
        re.findall(
            r"\b(?:[A-Za-z]\s+){3,}[A-Za-z]\b",
            text
        )
    )


# Inspect extracted table structure
def inspect_table(table):

    rows = len(table)

    columns = max(
        (len(row) for row in table),
        default=0
    )

    cells = [
        str(cell).strip()
        for row in table
        for cell in row
        if cell is not None and str(cell).strip()
    ]

    fragmented_cells = sum(
        count_fragmented_words(cell) > 0
        for cell in cells
    )

    oversized_cells = sum(
        len(cell) > 1000
        for cell in cells
    )

    multiline_cells = sum(
        cell.count("\n") >= 10
        for cell in cells
    )

    issues = []

    if rows < 2:
        issues.append("INSUFFICIENT_ROWS")

    if columns < 2:
        issues.append("SINGLE_COLUMN")

    if fragmented_cells:
        issues.append("FRAGMENTED_TEXT")

    if oversized_cells:
        issues.append("OVERSIZED_CELLS")

    if multiline_cells:
        issues.append("POSSIBLE_MERGED_ROWS")

    return {
        "rows": rows,
        "columns": columns,
        "fragmented_cells": fragmented_cells,
        "oversized_cells": oversized_cells,
        "multiline_cells": multiline_cells,
        "issues": issues
    }


# Compare extraction methods for each PDF page
def audit_pdf(file_path):

    reader = PdfReader(str(file_path))

    results = []

    with pdfplumber.open(file_path) as pdf:

        for page_number, page in enumerate(
            pdf.pages,
            start=1
        ):

            try:

                # Extract text using PyPDF
                pypdf_text = (
                    reader.pages[
                        page_number - 1
                    ].extract_text()
                    or ""
                )

                # Extract visually aligned text
                layout_text = (
                    page.extract_text(layout=True)
                    or ""
                )

                # Detect table structures
                tables = page.extract_tables()

                table_results = [
                    inspect_table(table)
                    for table in tables
                ]

                # Calculate normalized character counts
                pypdf_characters = len(
                    normalize_text(pypdf_text)
                )

                layout_characters = len(
                    normalize_text(layout_text)
                )

                # Detect fragmented text
                pypdf_fragments = (
                    count_fragmented_words(
                        pypdf_text
                    )
                )

                layout_fragments = (
                    count_fragmented_words(
                        layout_text
                    )
                )

                # Count tables requiring review
                problematic_tables = sum(
                    bool(table["issues"])
                    for table in table_results
                )

                # Identify extraction issues
                flags = []

                if not pypdf_characters:
                    flags.append("EMPTY_PYPDF_TEXT")

                if not layout_characters:
                    flags.append("EMPTY_LAYOUT_TEXT")

                if (
                    pypdf_characters < 200
                    or layout_characters < 200
                ):
                    flags.append("SHORT_PAGE")

                if pypdf_fragments:
                    flags.append(
                        "PYPDF_FRAGMENTED_TEXT"
                    )

                if layout_fragments:
                    flags.append(
                        "LAYOUT_FRAGMENTED_TEXT"
                    )

                if problematic_tables:
                    flags.append(
                        "TABLE_STRUCTURE_REVIEW"
                    )

                if tables:
                    flags.append(
                        "TABLE_CONTEXT_REVIEW"
                    )

                if (
                    "\ufffd" in pypdf_text
                    or "\ufffd" in layout_text
                ):
                    flags.append(
                        "POSSIBLE_ENCODING_ISSUE"
                    )

                # Check pages containing images
                image_count = len(page.images)

                if image_count and (
                    pypdf_characters < 200
                    or layout_characters < 200
                ):
                    flags.append(
                        "VISUAL_REVIEW_REQUIRED"
                    )

                # Compare text extraction coverage
                if pypdf_characters:

                    coverage_ratio = (
                        layout_characters
                        / pypdf_characters
                    )

                    if not 0.8 <= coverage_ratio <= 1.2:

                        flags.append(
                            "CHARACTER_COUNT_DIFFERENCE"
                        )

                else:
                    coverage_ratio = None

                # Suggest extraction review approach
                if problematic_tables:

                    recommendation = (
                        "MANUAL_TABLE_REVIEW"
                    )

                elif tables:

                    recommendation = (
                        "TEXT_AND_TABLE_REVIEW"
                    )

                elif flags:

                    recommendation = (
                        "TEXT_OR_VISUAL_REVIEW"
                    )

                else:

                    recommendation = (
                        "KEEP_EXISTING_TEXT_PROVISIONALLY"
                    )

                # Store page audit results
                results.append({
                    "page_number": page_number,
                    "pypdf_characters": (
                        pypdf_characters
                    ),
                    "layout_characters": (
                        layout_characters
                    ),
                    "pypdf_fragments": (
                        pypdf_fragments
                    ),
                    "layout_fragments": (
                        layout_fragments
                    ),
                    "coverage_ratio": (
                        coverage_ratio
                    ),
                    "table_count": len(tables),
                    "problematic_tables": (
                        problematic_tables
                    ),
                    "table_details": table_results,
                    "image_count": image_count,
                    "flags": flags,
                    "recommendation": (
                        recommendation
                    ),
                    "error": None
                })

            except Exception as error:

                results.append({
                    "page_number": page_number,
                    "error": str(error)
                })

            finally:

                page.close()

    return results


# Audit all remaining PDF documents
def audit_all_pdfs():

    document_count = 0
    page_count = 0
    detected_tables = 0
    problematic_tables = 0

    errors = []

    recommendations = Counter()
    flag_counts = Counter()

    metadata_files = sorted(
        METADATA_DIR.glob("*.json")
    )

    for metadata_path in metadata_files:

        try:

            # Load document metadata
            metadata = json.loads(
                metadata_path.read_text(
                    encoding="utf-8"
                )
            )

            file_path = Path(
                metadata["file_path"]
            )

            # Select PDF documents
            if file_path.suffix.lower() != ".pdf":
                continue

            # Skip completed IndiGo tariff document
            if (
                metadata["filename"]
                == "IndiGo_Tariff_Sheet_2026.pdf"
            ):
                continue

            document_count += 1

            print("\n" + "=" * 65)

            print(
                "Filename:",
                metadata["filename"]
            )

            print(
                "Airline:",
                metadata["airline"]
            )

            # Run extraction comparison
            results = audit_pdf(file_path)

            document_recommendations = Counter()

            review_pages = []

            for result in results:

                page_count += 1

                if result["error"]:

                    errors.append({
                        "filename": (
                            metadata["filename"]
                        ),
                        "page": (
                            result["page_number"]
                        ),
                        "error": result["error"]
                    })

                    continue

                detected_tables += (
                    result["table_count"]
                )

                problematic_tables += (
                    result["problematic_tables"]
                )

                recommendation = (
                    result["recommendation"]
                )

                recommendations[
                    recommendation
                ] += 1

                document_recommendations[
                    recommendation
                ] += 1

                flag_counts.update(
                    result["flags"]
                )

                # Display page comparison
                print(
                    f"\nPage {result['page_number']}"
                    f" | PyPDF: "
                    f"{result['pypdf_characters']}"
                    f" | Layout: "
                    f"{result['layout_characters']}"
                    f" | Tables: "
                    f"{result['table_count']}"
                )

                print(
                    "  Recommendation:",
                    recommendation
                )

                if result["flags"]:

                    review_pages.append(
                        result["page_number"]
                    )

                    print(
                        "  Flags:",
                        ", ".join(result["flags"])
                    )

                # Display problematic table details
                for index, table in enumerate(
                    result["table_details"],
                    start=1
                ):

                    if table["issues"]:

                        print(
                            f"  Table {index}: "
                            f"{table['rows']} rows, "
                            f"{table['columns']} columns"
                        )

                        print(
                            "  Table issues:",
                            ", ".join(table["issues"])
                        )

            # Display document summary
            print("\n--- DOCUMENT SUMMARY ---")

            print(
                "Pages inspected:",
                len(results)
            )

            print(
                "Pages requiring review:",
                review_pages
            )

            for status, count in (
                document_recommendations.items()
            ):

                print(status, ":", count)

        except Exception as error:

            errors.append({
                "metadata_file": metadata_path.name,
                "error": str(error)
            })

    # Display overall audit summary
    print("\n" + "=" * 65)

    print("--- PDF QUALITY AUDIT SUMMARY ---")

    print(
        "Documents audited:",
        document_count
    )

    print(
        "Pages inspected:",
        page_count
    )

    print(
        "Detected tables:",
        detected_tables
    )

    print(
        "Tables with structural flags:",
        problematic_tables
    )

    print(
        "Errors:",
        len(errors)
    )

    print("\n--- RECOMMENDATION COUNTS ---")

    for status, count in recommendations.items():

        print(status, ":", count)

    print("\n--- EXTRACTION ISSUE COUNTS ---")

    for flag, count in flag_counts.items():

        print(flag, ":", count)

    print("\n--- ERROR DETAILS ---")

    for error in errors:

        print(error)

    print("\nPolicy verification: PENDING")
    print("No existing files were modified.")


# Run PDF quality audit
if __name__ == "__main__":

    audit_all_pdfs()
