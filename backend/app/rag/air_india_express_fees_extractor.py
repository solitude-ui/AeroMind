import json
import re
import hashlib
import sys

from pathlib import Path
from collections import Counter

import pdfplumber

from backend.app.rag.config import DATA_DIR, METADATA_DIR


# Configure document details

TARGET_FILENAME = "Air_India_Express_Fees_and_Charges.pdf"

AIRLINE = "Air_India_Express"

STRUCTURED_DIR = DATA_DIR / "structured_tariffs" / AIRLINE

CURRENCY_CODES = {
    "INR", "USD", "AED", "BHD", "KWD",
    "MYR", "OMR", "QAR", "SAR", "SGD",
    "THB", "NPR", "BDT"
}


# Define domestic table specifications

DOMESTIC_SPECS = [
    ("Pre-book Add-on Packs", "addon_pack", 0, 10),
    ("Airport Add-on Packs", "addon_pack", 0, 8),
    ("Pre-book Cabin Baggage", "baggage_fee", 1, 1),
    ("Pre-book Checked Baggage", "baggage_fee", 1, 2),
    ("International Connecting Baggage", "baggage_fee", 1, 1),
    ("Pre-book Special Equipment", "handling_fee", 1, 1),
    ("Pre-book Handling Charge", "handling_fee", 1, 1),
    ("Airport Checked Baggage", "baggage_fee", 1, 2),
    ("Airport Special Equipment", "handling_fee", 1, 1),
    ("Domestic Seat Prices", "seat_fee", 0, 4),
    ("Domestic Other Fees and Charges", "service_fee", 0, 18),
    ("Domestic Classic Fare Rules", "fare_policy", 0, 4),
    ("Domestic Flex Fare Rules", "fare_policy", 0, 3)
]


# Define international table specifications

INTERNATIONAL_SPECS = [
    ("International Airport Lite Baggage", "baggage_fee", 0, 2),
    ("International Airport Excess Baggage", "baggage_fee", 0, 20),
    ("International Pre-book Lite Baggage", "baggage_fee", 0, 20),
    ("International Pre-book Baggage", "baggage_fee", 0, 20),
    ("International Seat Prices", "seat_fee", 0, 4),
    ("International Other Fees and Charges", "service_fee", 0, 21),
    ("International Flight Change Fees", "fare_policy", 0, 20)
]


# Define cancellation and codeshare specifications

FINAL_PAGE_SPECS = [
    ("International Classic and Flex Change Fees", "fare_policy", 0, 4),
    ("Singapore and Thailand Classic Change Fees", "fare_policy", 0, 2),
    ("International Value Business and Lite Cancellation", "fare_policy", 0, 22),
    ("International Classic and Flex Cancellation Fees", "fare_policy", 0, 3),
    ("Nepal Classic and Flex Cancellation Fees", "fare_policy", 0, 3),
    ("Thailand and Singapore Classic Cancellation Fees", "fare_policy", 0, 2),
    ("Codeshare Excess Baggage Charges", "baggage_fee", 0, 12)
]


PAGE_SPECS = {
    1: DOMESTIC_SPECS,
    2: INTERNATIONAL_SPECS,
    3: FINAL_PAGE_SPECS
}


# Normalize extracted text

def normalize_text(value):

    if value is None:
        return None

    return " ".join(str(value).split())


# Normalize numeric values without changing policy text

def normalize_value(value):

    if value is None:
        return None

    text = normalize_text(value)

    if re.fullmatch(r"[\d,\s]+", text):

        return re.sub(r"\s+", "", text)

    return text


# Calculate original PDF hash

def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for block in iter(
            lambda: file.read(65536),
            b""
        ):

            sha256.update(block)

    return sha256.hexdigest()


# Locate document metadata

def find_fees_metadata():

    matches = []

    for metadata_path in METADATA_DIR.glob("*.json"):

        metadata = json.loads(
            metadata_path.read_text(encoding="utf-8")
        )

        if (
            metadata.get("filename") == TARGET_FILENAME
            and metadata.get("airline") == AIRLINE
            and metadata.get("category") == "cancellation_refund"
        ):

            matches.append(metadata)

    if len(matches) != 1:

        raise ValueError(
            f"Expected one matching document, found {len(matches)}"
        )

    return matches[0]


# Create unique field names

def create_headers(raw_headers):

    headers = []

    for index, value in enumerate(raw_headers):

        header = normalize_text(value)

        if not header:

            header = f"column_{index}"

        if header in headers:

            header = f"{header}_{index}"

        headers.append(header)

    return headers


# Recover vertical merged cells using coordinates

def recover_vertical_cells(table, coordinates, row_index):

    raw_row = table[row_index]

    recovered = list(raw_row)

    recovered_columns = []

    row_boxes = [
        box
        for box in coordinates[row_index]
        if box is not None
    ]

    if not row_boxes:

        return recovered, recovered_columns

    row_top = max(box[1] for box in row_boxes)

    row_bottom = min(box[3] for box in row_boxes)

    if row_bottom <= row_top:

        return recovered, recovered_columns

    row_center = (row_top + row_bottom) / 2

    for column_index, value in enumerate(raw_row):

        if value is not None:

            continue

        for previous_index in range(
            row_index - 1,
            -1,
            -1
        ):

            previous_box = (
                coordinates[previous_index][column_index]
            )

            previous_value = (
                table[previous_index][column_index]
            )

            if previous_box is None:

                continue

            if (
                previous_box[1] <= row_center
                < previous_box[3]
                and previous_value is not None
            ):

                recovered[column_index] = previous_value

                recovered_columns.append({
                    "column_index": column_index,
                    "source_row": previous_index,
                    "value": previous_value
                })

            break

    return recovered, recovered_columns


# Extract non-table text from each page

def extract_page_notes(page, detected_tables):

    boxes = [
        table.bbox
        for table in detected_tables
    ]

    def outside_tables(obj):

        if obj.get("object_type") != "char":

            return True

        x = (obj["x0"] + obj["x1"]) / 2

        y = (obj["top"] + obj["bottom"]) / 2

        return not any(
            x0 <= x <= x1
            and top <= y <= bottom
            for x0, top, x1, bottom in boxes
        )

    filtered_page = page.filter(outside_tables)

    return filtered_page.extract_text() or ""


# Create common record metadata

def record_metadata(page_number, record_type):

    return {
        "airline": AIRLINE,
        "page_number": page_number,
        "record_type": record_type,
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }


# Apply document-specific corrections

def apply_record_corrections(record, table):

    page_number = record["page_number"]

    table_index = record["table_index"]

    row_number = record["row_number"]

    fields = record["fields"]

    conditions = record["conditions"]

    raw_row = record["raw_row"]

    headers = record["headers"]

    # Correct domestic add-on pack conditions

    if page_number == 1 and table_index in (0, 1):

        record["travel_scope"] = "domestic_and_international"

        record["currency"] = None

        first_value = normalize_text(raw_row[0]) or ""

        if "price" in first_value.lower():

            record["currency"] = "INR"

            if "international" in first_value.lower():

                record["travel_scope"] = "international"

            elif "domestic" in first_value.lower():

                record["travel_scope"] = "domestic"

            conditions.append(
                "Pack price applies to the travel scope "
                "specified in the source row."
            )

        # Recover priority baggage and boarding benefits

        if table_index == 0 and row_number in (7, 8):

            fields[headers[0]] = "Xpress Ahead"

            fields[headers[3]] = "Included"

            fields[headers[4]] = "Included"

        if table_index == 1 and row_number in (5, 6):

            fields[headers[0]] = "Xpress Ahead"

            fields[headers[3]] = "Included"

        # Recover merged airport seat benefit

        if table_index == 1 and row_number == 2:

            fields[headers[3]] = "All seats included"

    # Preserve international connecting baggage scope

    if page_number == 1 and table_index == 4:

        record["travel_scope"] = "international_connecting"

        conditions.append(
            "International Connecting Baggage (ICB). "
            "Refer to the associated page policy notes "
            "for eligibility conditions."
        )

    # Preserve domestic Lite refund condition

    if (
        page_number == 1
        and table_index == 10
        and row_number == 3
    ):

        record["currency"] = None

        record["policy_condition"] = normalize_text(
            raw_row[1]
        )

    # Link international Lite baggage weight condition

    if page_number == 2 and table_index == 0:

        weight_condition = normalize_text(table[2][0])

        if row_number == 1:

            conditions.append(weight_condition)

        elif row_number == 2:

            record["record_type"] = "policy_note"

            record["fields"] = {
                "condition": weight_condition
            }

            record["currency"] = None

            record["currency_amounts"] = {}

            record["policy_condition"] = weight_condition

    # Preserve route-specific baggage charges

    if page_number == 2 and table_index == 1:

        conditions.append(
            "Route-specific airport excess baggage "
            "charge per kilogram."
        )

    # Preserve fare class applicability

    if page_number == 2 and table_index == 2:

        conditions.append(
            "Applicable to LITE fare classes."
        )

    if page_number == 2 and table_index == 3:

        conditions.append(
            "Applicable to all other fare classes "
            "as specified in the source table."
        )

    # Correct merged currency conversion conditions

    if (
        page_number == 2
        and table_index == 5
        and row_number in (18, 19, 20)
    ):

        conversion_text = normalize_text(raw_row[2])

        if not conversion_text or (
            "auto conversion" not in conversion_text.lower()
        ):

            raise ValueError(
                "Unexpected currency conversion cell"
            )

        record["currency_amounts"] = {
            "INR": normalize_value(raw_row[1])
        }

        record["currency"] = "INR"

        record["currency_conversion"] = conversion_text

        record["fields"] = {
            headers[0]: normalize_text(raw_row[0]),
            "INR": normalize_value(raw_row[1]),
            "Currency conversion": conversion_text
        }

        conditions.append(
            "Auto Conversion applies to the merged "
            "non-INR currency columns in the source."
        )

    # Correct Nepal infant fee

    if (
        page_number == 2
        and table_index == 5
        and row_number == 21
    ):

        combined_text = normalize_text(
            " ".join(
                str(value)
                for value in raw_row[1:]
                if value is not None
            )
        )

        if not (
            re.search(r"6[\s,]*000", combined_text)
            and re.search(r"10[\s,]*000", combined_text)
        ):

            raise ValueError(
                "Unexpected Nepal infant fee values"
            )

        record["currency"] = None

        record["currency_amounts"] = {
            "INR": "6000",
            "NPR": "10000"
        }

        record["fields"] = {
            "Service": normalize_text(raw_row[0]),
            "INR": "6000",
            "NPR": "10000"
        }

        record["original_currency_text"] = combined_text

        conditions.append(
            "Infant fee applicable to Nepal."
        )

    # Preserve country-specific fare rules

    if page_number == 3:

        if table_index in (1, 5):

            conditions.append(
                "Applicable to Singapore and Thailand."
            )

        elif table_index == 4:

            conditions.append(
                "Applicable to Nepal."
            )

    # Correct merged cancellation policy cells

    if (
        page_number == 3
        and table_index == 2
        and row_number in (21, 22)
    ):

        policy_condition = normalize_text(raw_row[3])

        record["currency"] = None

        record["currency_amounts"] = {}

        record["policy_condition"] = policy_condition

        record["fields"]["Base Currency"] = None

        record["fields"]["Price"] = None

        conditions.append(policy_condition)

    # Preserve codeshare baggage currency

    if page_number == 3 and table_index == 6:

        record["currency"] = "USD"

        record["travel_scope"] = "international_codeshare"

    return record


# Extract structured records from a table

def extract_table_records(
    page_number,
    table_index,
    detected_table,
    specification
):

    section_title, record_type, header_index, expected_count = (
        specification
    )

    table = detected_table.extract()

    coordinates = [
        row.cells
        for row in detected_table.rows
    ]

    raw_headers = list(table[header_index])

    headers = create_headers(raw_headers)

    actual_count = len(table) - header_index - 1

    if actual_count != expected_count:

        raise ValueError(
            f"Unexpected record count on page {page_number}, "
            f"table {table_index}: {actual_count}"
        )

    records = []

    for row_index in range(
        header_index + 1,
        len(table)
    ):

        raw_row = list(table[row_index])

        if len(raw_row) != len(headers):

            raise ValueError(
                f"Column mismatch on page {page_number}, "
                f"table {table_index}, row {row_index}"
            )

        recovered_row, recovered_columns = (
            recover_vertical_cells(
                table,
                coordinates,
                row_index
            )
        )

        normalized_row = [
            normalize_value(value)
            for value in recovered_row
        ]

        fields = dict(zip(headers, normalized_row))

        currency_amounts = {
            key: value
            for key, value in fields.items()
            if key in CURRENCY_CODES
            and value is not None
        }

        currency = (
            fields.get("Base Currency")
            or fields.get("Currency")
        )

        if currency not in CURRENCY_CODES:

            currency = None

        if page_number == 1:

            currency = "INR"

        if page_number == 2 and table_index == 4:

            currency = "INR"

        # Preserve missing cells and their coordinates

        missing_columns = [
            index
            for index, value in enumerate(raw_row)
            if value is None
        ]

        blank_columns = [
            index
            for index, value in enumerate(raw_row)
            if isinstance(value, str)
            and not value.strip()
        ]

        record = {
            **record_metadata(
                page_number,
                record_type
            ),

            "table_index": table_index,

            "row_number": row_index,

            "section_title": section_title,

            "travel_scope": (
                "domestic"
                if page_number == 1
                else "international"
            ),

            "currency": currency,

            "currency_amounts": currency_amounts,

            "fields": fields,

            "conditions": [],

            "headers": headers,

            "raw_headers": raw_headers,

            "raw_row": raw_row,

            "missing_columns": missing_columns,

            "blank_columns": blank_columns,

            "cell_coordinates": coordinates[row_index],

            "recovered_columns": recovered_columns,

            "policy_condition": None
        }

        record = apply_record_corrections(
            record,
            table
        )

        records.append(record)

    raw_table = {
        "page_number": page_number,
        "table_index": table_index,
        "section_title": section_title,
        "header_index": header_index,
        "bounding_box": detected_table.bbox,
        "rows": table,
        "cell_coordinates": coordinates
    }

    return records, raw_table


# Extract the complete fees document

def extract_fees_document(metadata):

    file_path = Path(metadata["file_path"])

    if not file_path.exists():

        raise FileNotFoundError(file_path)

    if calculate_file_hash(file_path) != metadata["file_hash"]:

        raise ValueError("Original PDF hash mismatch")

    records = []

    raw_tables = []

    raw_policy_pages = []

    policy_notes = []

    with pdfplumber.open(file_path) as pdf:

        if len(pdf.pages) != 3:

            raise ValueError("Unexpected PDF page count")

        for page_number, page in enumerate(
            pdf.pages,
            start=1
        ):

            detected_tables = page.find_tables()

            specifications = PAGE_SPECS[page_number]

            if len(detected_tables) != len(specifications):

                raise ValueError(
                    f"Unexpected table count on page {page_number}"
                )

            # Preserve complete original page text

            page_text = page.extract_text() or ""

            outside_table_text = extract_page_notes(
                page,
                detected_tables
            )

            raw_policy_pages.append({
                "page_number": page_number,
                "text": page_text,
                "outside_table_text": outside_table_text
            })

            # Preserve non-table policy text separately

            if outside_table_text.strip():

                policy_notes.append({
                    **record_metadata(
                        page_number,
                        "policy_note"
                    ),

                    "section_title": (
                        f"Page {page_number} Additional Policy Text"
                    ),

                    "text": normalize_text(
                        outside_table_text
                    ),

                    "raw_text": outside_table_text,

                    "requires_semantic_review": True
                })

            # Extract every table

            for table_index, detected_table in enumerate(
                detected_tables
            ):

                extracted_records, raw_table = (
                    extract_table_records(
                        page_number,
                        table_index,
                        detected_table,
                        specifications[table_index]
                    )
                )

                records.extend(extracted_records)

                raw_tables.append(raw_table)

    # Link page 3 currency exchange conditions

    page3_text = raw_policy_pages[2]["text"]

    exchange_notes = re.findall(
        r"\*Above charges are applicable.*?"
        r"currency exchange rate\*",
        page3_text,
        flags=re.DOTALL | re.IGNORECASE
    )

    exchange_notes = list(dict.fromkeys(
        normalize_text(note)
        for note in exchange_notes
    ))

    # Link exchange conditions to relevant fee matrices

    for record in records:

        if (
            record["page_number"] == 3
            and record["table_index"] in (0, 1, 3, 4, 5)
        ):

            record["conditions"].extend(
                exchange_notes
            )

    return {
        "document_id": metadata["document_id"],

        "filename": metadata["filename"],

        "airline": metadata["airline"],

        "category": metadata["category"],

        "file_path": metadata["file_path"],

        "file_hash": metadata["file_hash"],

        "source_url": metadata.get("source_url"),

        "candidate_source_url": metadata.get(
            "candidate_source_url"
        ),

        "source_verification": metadata.get(
            "source_verification"
        ),

        "total_pages": 3,

        "included_policy_pages": [1, 2, 3],

        "total_tables": len(raw_tables),

        "total_records": len(records),

        "records": records,

        "policy_notes": policy_notes,

        "currency_exchange_notes": exchange_notes,

        "raw_tables": raw_tables,

        "raw_policy_pages": raw_policy_pages,

        "extraction_method": (
            "air_india_express_structured_fees"
        ),

        "structural_validation_status": "PENDING",

        "verification_status": "PENDING",

        "retrieval_eligible": False
    }


# Locate a specific structured record

def get_record(
    data,
    page_number,
    table_index,
    row_number
):

    return next(
        record
        for record in data["records"]

        if (
            record["page_number"] == page_number
            and record["table_index"] == table_index
            and record["row_number"] == row_number
        )
    )


# Validate the complete structured document

def validate_fees_data(data):

    records = data["records"]

    page_distribution = Counter(
        record["page_number"]
        for record in records
    )

    table_distribution = Counter(
        table["page_number"]
        for table in data["raw_tables"]
    )

    raw_table_lookup = {
        (
            table["page_number"],
            table["table_index"]
        ): table["rows"]

        for table in data["raw_tables"]
    }

    def record(page, table, row):

        return get_record(
            data,
            page,
            table,
            row
        )

    checks = {

        "original_pdf_hash": (
            calculate_file_hash(data["file_path"])
            == data["file_hash"]
        ),

        "total_pages": (
            data["total_pages"] == 3
        ),

        "total_tables": (
            len(data["raw_tables"]) == 27
        ),

        "total_records": (
            len(records) == 211
        ),

        "page_record_distribution": (
            dict(page_distribution)
            == {1: 56, 2: 107, 3: 48}
        ),

        "page_table_distribution": (
            dict(table_distribution)
            == {1: 13, 2: 7, 3: 7}
        ),

        "unique_record_identity": (
            len({
                (
                    item["page_number"],
                    item["table_index"],
                    item["row_number"]
                )

                for item in records

            }) == len(records)
        ),

        "all_table_counts": all(
            sum(
                item["page_number"] == page_number
                and item["table_index"] == table_index
                for item in records
            ) == specification[3]

            for page_number, specs in PAGE_SPECS.items()

            for table_index, specification in enumerate(specs)
        ),

        "prebook_priority_baggage": (
            record(1, 0, 7)["fields"]["Xperience Pack"]
            == "Included"
        ),

        "prebook_priority_boarding": (
            record(1, 0, 8)["fields"]["Xecutive Pack"]
            == "Included"
        ),

        "airport_merged_seat_benefit": (
            record(1, 1, 2)["fields"]["Airport Xecutive Pack"]
            == "All seats included"
        ),

        "airport_priority_boarding": (
            record(1, 1, 6)["fields"]["Airport Xecutive Pack"]
            == "Included"
        ),

        "split_numeric_amount": (
            "10,500" in record(1, 3, 2)["fields"].values()
        ),

        "lite_baggage_allowance": (
            "0 Kgs" in record(1, 3, 2)["fields"].values()
        ),

        "other_fare_baggage_allowance": (
            "15 kgs" in record(1, 3, 3)["fields"].values()
        ),

        "international_bundle_scope": (
            record(1, 0, 10)["travel_scope"]
            == "international"
        ),

        "icb_scope": (
            record(1, 4, 2)["travel_scope"]
            == "international_connecting"
        ),

        "domestic_lite_refund": (
            "Taxes Refundable Only"
            in record(1, 10, 3)["policy_condition"]
        ),

        "domestic_classic_cancellation": (
            "3,500" in record(1, 11, 4)["fields"].values()
        ),

        "domestic_flex_cancellation": (
            "1500" in record(1, 12, 3)["fields"].values()
        ),

        "international_lite_inr": (
            record(2, 0, 1)["currency_amounts"]["INR"]
            == "4500"
        ),

        "international_lite_aed": (
            record(2, 0, 1)["currency_amounts"]["AED"]
            == "184"
        ),

        "international_lite_weight_condition": (
            "After 21 kgs"
            in record(2, 0, 1)["conditions"][0]
        ),

        "india_uae_baggage_price": (
            record(2, 1, 1)["fields"]["Price Per Kg"]
            == "1500-1650"
        ),

        "uae_india_baggage_currency": (
            record(2, 1, 2)["currency"] == "AED"
        ),

        "uae_india_baggage_price": (
            record(2, 1, 2)["fields"]["Price Per Kg"]
            == "68-75"
        ),

        "international_lite_prebook": (
            record(2, 2, 1)["fields"]["LB20"] == "11"
        ),

        "international_seat_price": (
            record(2, 4, 1)["fields"]["Pre/Post Book Price"]
            == "Up to INR 3700"
        ),

        "international_convenience_fee": (
            record(2, 5, 1)["currency_amounts"]["INR"]
            == "549"
        ),

        "auto_conversion_conditions": all(
            "auto conversion"
            in record(2, 5, row).get(
                "currency_conversion", ""
            ).lower()

            for row in (18, 19, 20)
        ),

        "auto_conversion_not_currency_amount": all(
            set(
                record(2, 5, row)["currency_amounts"]
            ) == {"INR"}

            for row in (18, 19, 20)
        ),

        "contact_center_fee_values": (
            [
                record(2, 5, row)["currency_amounts"]["INR"]

                for row in (18, 19, 20)

            ] == ["550", "50", "500"]
        ),

        "nepal_infant_fee": (
            record(2, 5, 21)["currency_amounts"]
            == {"INR": "6000", "NPR": "10000"}
        ),

        "international_classic_change_fee": (
            record(3, 0, 2)["currency_amounts"]["INR"]
            == "2000"
        ),

        "singapore_thailand_change_fee": (
            record(3, 1, 2)["currency_amounts"]["INR"]
            == "3000"
        ),

        "india_uae_cancellation": (
            record(3, 2, 1)["fields"]["Price"]
            == "8000"
        ),

        "uae_india_cancellation": (
            record(3, 2, 2)["currency"] == "AED"

            and record(3, 2, 2)["fields"]["Price"]
            == "350"
        ),

        "merged_value_business_policy": (
            record(3, 2, 21)["currency"] is None

            and "100% Base Fare + Fuel Surcharge"
            in record(3, 2, 21)["policy_condition"]
        ),

        "merged_lite_refund_policy": (
            record(3, 2, 22)["currency"] is None

            and "Taxes Refundable Only"
            in record(3, 2, 22)["policy_condition"]
        ),

        "international_classic_cancellation": (
            record(3, 3, 2)["currency_amounts"]["INR"]
            == "6000"
        ),

        "nepal_classic_cancellation": (
            record(3, 4, 2)["currency_amounts"]["NPR"]
            == "6500"
        ),

        "nepal_flex_cancellation": (
            record(3, 4, 3)["currency_amounts"]["INR"]
            == "2000"
        ),

        "thailand_singapore_cancellation": (
            record(3, 5, 1)["currency_amounts"]["INR"]
            == "5000"
        ),

        "codeshare_baggage_currency": all(
            record(3, 6, row)["currency"] == "USD"

            for row in range(1, 13)
        ),

        "codeshare_additional_piece": (
            record(3, 6, 1)["currency_amounts"]["USD"]
            == "240"
        ),

        "codeshare_25kg_baggage": (
            record(3, 6, 12)["currency_amounts"]["USD"]
            == "450"
        ),

        "currency_exchange_notes_preserved": (
            len(data["currency_exchange_notes"]) >= 1
        ),

        "raw_rows_preserved": all(
            item["raw_row"]
            == raw_table_lookup[
                (
                    item["page_number"],
                    item["table_index"]
                )
            ][item["row_number"]]

            for item in records
        ),

        "raw_page_text_preserved": (
            len(data["raw_policy_pages"]) == 3

            and all(
                page["text"].strip()
                for page in data["raw_policy_pages"]
            )
        ),

        "valid_currency_codes": all(
            item["currency"] is None
            or item["currency"] in CURRENCY_CODES

            for item in records
        ),

        "missing_cells_preserved": all(
            item["missing_columns"]
            == [
                index
                for index, value in enumerate(item["raw_row"])
                if value is None
            ]

            for item in records
        ),

        "policy_verification_pending": (
            data["verification_status"] == "PENDING"

            and all(
                item["verification_status"] == "PENDING"

                for item in (
                    records + data["policy_notes"]
                )
            )
        ),

        "retrieval_disabled": (
            data["retrieval_eligible"] is False

            and all(
                item["retrieval_eligible"] is False

                for item in (
                    records + data["policy_notes"]
                )
            )
        )
    }

    return checks


# Run structural extraction and validation

def main():

    if hasattr(sys.stdout, "reconfigure"):

        sys.stdout.reconfigure(
            errors="backslashreplace"
        )

    metadata = find_fees_metadata()

    print("\n--- AIR INDIA EXPRESS FEES EXTRACTION ---")

    print("Filename:", metadata["filename"])

    print("Airline:", metadata["airline"])

    print("Source URL:", metadata.get("source_url"))

    print(
        "Source verification:",
        metadata.get("source_verification")
    )

    data = extract_fees_document(metadata)

    checks = validate_fees_data(data)

    data["validation_checks"] = checks

    data["structural_validation_status"] = (
        "PASS"
        if all(checks.values())
        else "FAIL"
    )

    # Display page-wise record counts

    print("\n--- PAGE-WISE RECORD COUNTS ---")

    page_distribution = Counter(
        record["page_number"]
        for record in data["records"]
    )

    for page_number, count in sorted(
        page_distribution.items()
    ):

        print(f"Page {page_number}: {count} records")

    # Display record distribution

    print("\n--- RECORD DISTRIBUTION ---")

    record_distribution = Counter(
        record["record_type"]
        for record in data["records"]
    )

    for record_type, count in sorted(
        record_distribution.items()
    ):

        print(f"{record_type}: {count}")

    # Display extracted policy text

    print("\n--- ADDITIONAL POLICY TEXT ---")

    for note in data["policy_notes"]:

        print(
            f"\nPage {note['page_number']}:"
        )

        print(note["raw_text"])

    # Display currency exchange conditions

    print("\n--- CURRENCY EXCHANGE CONDITIONS ---")

    for note in data["currency_exchange_notes"]:

        print(note)

    # Display validation checks

    print("\n--- VALIDATION CHECKS ---")

    for name, passed in checks.items():

        print(
            f"{name}: {'PASS' if passed else 'FAIL'}"
        )

    # Display final summary

    print("\n--- FINAL EXTRACTION SUMMARY ---")

    print("Total pages:", data["total_pages"])

    print("Total tables:", data["total_tables"])

    print("Structured table records:", len(data["records"]))

    print("Additional policy text blocks:", len(data["policy_notes"]))

    print(
        "Currency exchange conditions:",
        len(data["currency_exchange_notes"])
    )

    print("Total validation checks:", len(checks))

    print("Passed:", sum(checks.values()))

    print("Failed:", len(checks) - sum(checks.values()))

    print(
        "Structural validation:",
        data["structural_validation_status"]
    )

    print("Policy verification: PENDING")

    print("Retrieval eligible: False")

    print("No JSON files saved.")

    if not all(checks.values()):

        raise ValueError(
            "Air India Express extraction validation failed"
        )

    print(
        "\nAir India Express structured extraction "
        "completed successfully!"
    )


if __name__ == "__main__":

    main()