
import json
import re
import hashlib

from pathlib import Path

import pdfplumber

from backend.app.rag.config import (
    DATA_DIR,
    METADATA_DIR
)


TARGET_FILENAME = "Alliance_Air_Domestic_Tariff_Sheet_2026.pdf"

STRUCTURED_DIR = (
    DATA_DIR / "structured_tariffs" / "Alliance_Air"
)

FEE_FIELDS = [
    "arrival_udf",
    "development_fee",
    "cute_fee",
    "user_development_fee",
    "passenger_service_fee",
    "aviation_security_fee"
]


# Normalize whitespace
def normalize_text(text):

    return " ".join(text.split())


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


# Locate Alliance Air tariff metadata
def find_tariff_metadata():

    matches = []

    for path in METADATA_DIR.glob("*.json"):

        metadata = json.loads(
            path.read_text(encoding="utf-8")
        )

        if (
            metadata["filename"] == TARGET_FILENAME
            and metadata["airline"] == "Alliance_Air"
            and metadata["category"] == "cancellation_refund"
        ):

            matches.append(metadata)

    if len(matches) != 1:

        raise ValueError(
            f"Expected one tariff document, found {len(matches)}"
        )

    return matches[0]


# Recover rows without removing repeated characters
def recover_rows(page):

    words = page.extract_words(
        x_tolerance=0.3,
        y_tolerance=0.3,
        use_text_flow=False
    )

    rows = []

    for word in sorted(
        words,
        key=lambda w: (w["top"], w["x0"])
    ):

        if (
            not rows
            or abs(word["top"] - rows[-1]["top"]) > 0.7
        ):

            rows.append({
                "top": word["top"],
                "words": [word]
            })

        else:

            rows[-1]["words"].append(word)

    for row in rows:

        row["words"].sort(
            key=lambda word: word["x0"]
        )

        row["tokens"] = [
            word["text"]
            for word in row["words"]
        ]

        row["text"] = " ".join(row["tokens"])

    return rows


# Preserve common record metadata
def record_metadata(page_number, record_type):

    return {
        "page_number": page_number,
        "record_type": record_type,
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }


# Extract expired promotional fares
def extract_promotional_fares(rows):

    records = []

    for row in rows:

        if not 118 <= row["top"] <= 149:
            continue

        tokens = row["tokens"]

        if len(tokens) < 4:
            continue

        if not tokens[0].isdigit():
            continue

        if not re.fullmatch(
            r"[A-Z]{3}-[A-Z]{3}",
            tokens[1]
        ):
            continue

        if not tokens[-1].isdigit():

            raise ValueError(
                f"Invalid promotional fare: {row['text']}"
            )

        records.append({
            **record_metadata(2, "promotional_fare"),
            "section_title": "FareSeFursat Basic Fares",
            "serial_number": int(tokens[0]),
            "route": tokens[1],
            "sector": " ".join(tokens[2:-1]),
            "basic_fare": int(tokens[-1]),
            "currency": "INR",
            "effective_from": "2026-04-01",
            "effective_to": "2026-06-30",
            "policy_status": "HISTORICAL",
            "is_live_price": False
        })

    return records


# Validate published fee values
def is_fee_value(value):

    return bool(
        re.fullmatch(
            r"-|\d+(?:\.\d+)?\**",
            value
        )
    )


# Extract normal airport tax rows
def extract_airport_taxes(rows):

    records = []

    for index, row in enumerate(rows):

        if not 180 <= row["top"] <= 329:
            continue

        tokens = row["tokens"]

        if len(tokens) < 8:
            continue

        if not tokens[0].isdigit():
            continue

        serial_number = int(tokens[0])

        if serial_number in [13, 14]:
            continue

        fees = tokens[-6:]

        if not all(
            is_fee_value(value)
            for value in fees
        ):

            raise ValueError(
                f"Invalid airport tax row: {row['text']}"
            )

        station = " ".join(tokens[1:-6])

        if not station:

            raise ValueError(
                "Airport station name missing"
            )

        if index + 1 >= len(rows):

            raise ValueError("GST row missing")

        gst_row = rows[index + 1]

        gst = gst_row["text"]

        if (
            gst_row["top"] - row["top"] > 1.5
            or not re.fullmatch(r"\d+\.\d+%", gst)
        ):

            raise ValueError(
                f"GST missing for {station}"
            )

        records.append({
            **record_metadata(2, "airport_tax"),
            "section_title": "Domestic Taxes / Fees / Charges",
            "serial_number": serial_number,
            "station": station,
            **dict(zip(FEE_FIELDS, fees)),
            "gst": gst,
            "currency": "INR",
            "extraction_method": "coordinate_rows"
        })

    return records


# Preserve original Chandigarh coordinate rows
def extract_chandigarh_rows(rows):

    return [
        {
            "top": row["top"],
            "text": row["text"],
            "words": row["words"]
        }
        for row in rows
        if 205 <= row["top"] <= 213
    ]


# Extract multiline Chandigarh airport tax records
def extract_chandigarh_taxes(rows):

    columns = {
        "serial_number": (60, 67),
        "station": (68, 85),
        "arrival_udf": (90, 105),
        "development_fee": (110, 125),
        "cute_fee": (130, 145),
        "user_development_fee": (150, 170),
        "passenger_service_fee": (175, 190),
        "aviation_security_fee": (195, 215),
        "gst": (218, 230)
    }

    records = []

    row_ranges = [
        (205, 209, 13, "378"),
        (210, 213, 14, "856")
    ]

    for (
        y_min,
        y_max,
        expected_serial,
        expected_udf
    ) in row_ranges:

        cells = {
            name: []
            for name in columns
        }

        for row in rows:

            if not y_min <= row["top"] <= y_max:
                continue

            for word in row["words"]:

                x = word["x0"]

                matched = False

                for name, (x_min, x_max) in columns.items():

                    if x_min <= x < x_max:

                        cells[name].append(word["text"])

                        matched = True

                        break

                if not matched:

                    raise ValueError(
                        f"Unmapped Chandigarh word: {word['text']}"
                    )

        values = {
            name: " ".join(tokens)
            for name, tokens in cells.items()
        }

        if not all(values.values()):

            raise ValueError(
                "Missing Chandigarh column value"
            )

        serial_number = int(values["serial_number"])

        if serial_number != expected_serial:

            raise ValueError(
                "Unexpected Chandigarh serial number"
            )

        if values["user_development_fee"] != expected_udf:

            raise ValueError(
                "Unexpected Chandigarh UDF"
            )

        station_match = re.fullmatch(
            r"Chandigarh\s+\((.+)\)",
            values["station"]
        )

        if not station_match:

            raise ValueError(
                "Chandigarh distance condition missing"
            )

        distance_condition = station_match.group(1)

        expected_condition = (
            "Upto 306kms"
            if serial_number == 13
            else "More than 306kms"
        )

        if distance_condition != expected_condition:

            raise ValueError(
                "Unexpected distance condition"
            )

        for field in FEE_FIELDS:

            if not is_fee_value(values[field]):

                raise ValueError(
                    f"Invalid fee value: {field}"
                )

        if values["gst"] != "5.00%":

            raise ValueError(
                "Unexpected Chandigarh GST"
            )

        records.append({
            **record_metadata(2, "airport_tax"),
            "section_title": "Domestic Taxes / Fees / Charges",
            "serial_number": serial_number,
            "station": "Chandigarh",
            "distance_condition": distance_condition,
            **{
                field: values[field]
                for field in FEE_FIELDS
            },
            "gst": values["gst"],
            "currency": "INR",
            "extraction_method": "coordinate_cells"
        })

    return records


# Extract tax remarks
def extract_tax_remarks(rows):

    return [
        {
            **record_metadata(2, "policy_note"),
            "section_title": "Tax Remarks and Notings",
            "text": row["text"]
        }
        for row in rows
        if 336 <= row["top"] <= 350
    ]


# Preserve revised and historical policy rows
def extract_fare_policy_rows(rows):

    revised_rows = []

    historical_rows = []

    additional_notes = []

    for row in rows:

        if 129 <= row["top"] <= 228:

            revised_rows.append(row)

        elif 244 <= row["top"] <= 347:

            historical_rows.append(row)

        elif row["top"] >= 355:

            additional_notes.append(row["text"])

    return {
        "revised_policy": {
            "effective_from": "2026-03-26",
            "effective_to": None,
            "policy_status": "LATEST_IN_DOCUMENT",
            "rows": revised_rows,
            "verification_status": "PENDING",
            "retrieval_eligible": False
        },
        "historical_policy": {
            "effective_from": "2025-08-01",
            "effective_to": "2026-03-25",
            "policy_status": "HISTORICAL",
            "rows": historical_rows,
            "verification_status": "PENDING",
            "retrieval_eligible": False
        },
        "additional_notes": additional_notes
    }


# Extract text from specific table cells
def extract_cell_text(
    rows,
    x_min,
    x_max,
    y_min,
    y_max
):

    tokens = []

    for row in rows:

        if not y_min <= row["top"] <= y_max:
            continue

        for word in row["words"]:

            if x_min <= word["x0"] < x_max:

                tokens.append(word["text"])

    return normalize_text(" ".join(tokens))


# Recover RBD codes
def extract_rbd_codes(text):

    cleaned = re.sub(
        r"[\s()]",
        "",
        text
    )

    codes = [
        code
        for code in cleaned.split(",")
        if code
    ]

    if not codes or not all(
        re.fullmatch(r"[A-Z]{1,2}", code)
        for code in codes
    ):

        raise ValueError(
            f"Invalid RBD codes: {text}"
        )

    return codes


# Convert fare policy tables into structured records
def extract_fare_family_policies(policy, historical=False):

    rows = policy["rows"]

    columns = [
        ("Super Saver", 116, 150),
        ("Value", 150, 181),
        ("Flexible", 181, 216)
    ]

    # Define table row boundaries
    if historical:

        ranges = {
            "header": (248, 249),
            "rbd": (254, 257),
            "free_change": (265, 271),
            "change_fee": (278, 285),
            "free_cancellation": (291, 297),
            "cancellation_0_3": (304.5, 308),
            "cancellation_4_plus": (316, 320),
            "cutoff": (330, 335),
            "no_show": (346, 347)
        }

        expected_hours = 24

    else:

        ranges = {
            "header": (134, 135),
            "rbd": (140, 143),
            "free_change": (150, 156),
            "change_fee": (163, 169),
            "free_cancellation": (174, 180),
            "cancellation_0_3": (187, 191),
            "cancellation_4_plus": (199, 203),
            "cutoff": (212, 218),
            "no_show": (227, 228)
        }

        expected_hours = 48

    records = []

    # Recover shared booking conditions
    change_condition = extract_cell_text(
        rows,
        86,
        116,
        *ranges["free_change"]
    )

    cancellation_condition = extract_cell_text(
        rows,
        86,
        116,
        *ranges["free_cancellation"]
    )

    for condition in [
        change_condition,
        cancellation_condition
    ]:

        if (
            f"{expected_hours} hours" not in condition
            or "at least 7 days" not in condition
        ):

            raise ValueError(
                f"Unexpected booking condition: {condition}"
            )

    for family, x_min, x_max in columns:

        # Recover each fare family's original cells
        cells = {
            field: extract_cell_text(
                rows,
                x_min,
                x_max,
                y_min,
                y_max
            )
            for field, (y_min, y_max) in ranges.items()
        }

        if not all(cells.values()):

            raise ValueError(
                f"Missing policy cell for {family}"
            )

        if cells["header"] != f"Alliance {family}":

            raise ValueError(
                f"Unexpected fare family: {cells['header']}"
            )

        rbd_codes = extract_rbd_codes(cells["rbd"])

        # Preserve the original merged change fee cell
        change_fee = normalize_text(
            cells["change_fee"]
        )

        # Preserve original cancellation fee conditions
        cancellation_0_3 = cells["cancellation_0_3"]

        cancellation_4_plus = cells[
            "cancellation_4_plus"
        ]

        cutoff_text = cells["cutoff"]

        if (
            "2 hours before the departure" not in cutoff_text
            or "no show charges will apply" not in cutoff_text
        ):

            raise ValueError(
                f"Invalid cutoff policy: {family}"
            )

        records.append({
            **record_metadata(3, "fare_family_policy"),

            "section_title": (
                "Historical Domestic Fare Rules"
                if historical
                else "Revised Domestic Fare Rules"
            ),

            "fare_family": family,

            "rbd_codes": rbd_codes,

            "effective_from": policy["effective_from"],

            "effective_to": policy["effective_to"],

            "policy_status": policy["policy_status"],

            "currency": "INR",

            "fee_applicability": "Per person per sector",

            "free_change_window_hours": expected_hours,

            "minimum_advance_booking_days": 7,

            "free_change_fee": cells["free_change"],

            "free_change_condition": change_condition,

            "change_fee_0_3_days": change_fee,

            "change_fee_4_plus_days": change_fee,

            "free_cancellation_window_hours": expected_hours,

            "free_cancellation_fee": cells[
                "free_cancellation"
            ],

            "free_cancellation_condition": (
                cancellation_condition
            ),

            "cancellation_fee_0_3_days": (
                cancellation_0_3
            ),

            "cancellation_fee_4_plus_days": (
                cancellation_4_plus
            ),

            "change_cancellation_cutoff_hours": 2,

            "change_cancellation_cutoff_text": (
                cutoff_text
            ),

            "no_show_refund": cells["no_show"],

            "raw_cells": cells,

            "extraction_method": "coordinate_cells"
        })

    return records


# Convert additional policy notes into complete sections
def extract_additional_policy_notes(lines):

    if len(lines) != 14:

        raise ValueError(
            f"Unexpected additional note count: {len(lines)}"
        )

    # Join wrapped cancellation charge conditions
    cancellation_limit = normalize_text(
        " ".join(lines[0:2])
    )

    # Preserve general fee conditions
    general_conditions = "\n".join(
        lines[3:6]
    )

    # Preserve flight disruption rules
    disruption_rules = "\n".join(
        lines[6:11]
    )

    # Preserve infant ticket conditions
    infant_policy = lines[11]

    # Preserve tariff update and disclaimer
    disclaimer = "\n".join(
        lines[12:14]
    )

    notes = [
        (
            "Cancellation Charge Limit",
            cancellation_limit
        ),
        (
            "General Fee Conditions",
            general_conditions
        ),
        (
            "Flight Disruption Rules",
            disruption_rules
        ),
        (
            "Infant Ticket Fee Rules",
            infant_policy
        ),
        (
            "Tariff Disclaimer and Update Date",
            disclaimer
        )
    ]

    records = []

    for title, text in notes:

        records.append({
            **record_metadata(3, "policy_note"),
            "section_title": title,
            "text": text
        })

    return records


# Extract Alliance Air tariff information
def extract_tariff_document(metadata):

    file_path = Path(metadata["file_path"])

    if not file_path.is_file():

        raise FileNotFoundError(file_path)

    if calculate_file_hash(file_path) != metadata["file_hash"]:

        raise ValueError(
            "Original PDF hash mismatch"
        )

    with pdfplumber.open(file_path) as pdf:

        if len(pdf.pages) != 3:

            raise ValueError(
                "Unexpected PDF page count"
            )

        page_two = recover_rows(pdf.pages[1])

        page_three = recover_rows(pdf.pages[2])

        # Extract historical promotional fares
        promotional_fares = extract_promotional_fares(
            page_two
        )

        # Extract normal airport taxes
        normal_airport_taxes = extract_airport_taxes(
            page_two
        )

        # Extract Chandigarh multiline records
        chandigarh_rows = extract_chandigarh_rows(
            page_two
        )

        chandigarh_taxes = extract_chandigarh_taxes(
            chandigarh_rows
        )

        # Combine all airport tax records
        airport_taxes = sorted(
            normal_airport_taxes + chandigarh_taxes,
            key=lambda record: record["serial_number"]
        )

        # Extract tax remarks
        tax_remarks = extract_tax_remarks(page_two)

        # Preserve original fare policy rows
        fare_policies = extract_fare_policy_rows(
            page_three
        )

        # Extract revised fare-family policies
        revised_fare_policies = extract_fare_family_policies(
            fare_policies["revised_policy"],
            historical=False
        )

        # Extract historical fare-family policies
        historical_fare_policies = extract_fare_family_policies(
            fare_policies["historical_policy"],
            historical=True
        )

        # Extract additional policy notes
        additional_policy_notes = (
            extract_additional_policy_notes(
                fare_policies["additional_notes"]
            )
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

        "document_updated_date": "2026-04-02",

        "total_pages": 3,

        "included_policy_pages": [2, 3],

        "excluded_static_fare_pages": [1],

        "static_fares_preserved_in_original_pdf": True,

        "promotional_fares": promotional_fares,

        "airport_taxes": airport_taxes,

        "normal_airport_tax_count": len(
            normal_airport_taxes
        ),

        "chandigarh_tax_count": len(
            chandigarh_taxes
        ),

        "chandigarh_raw_rows": chandigarh_rows,

        "tax_remarks": tax_remarks,

        "fare_policies": fare_policies,

        "revised_fare_policies": revised_fare_policies,

        "historical_fare_policies": historical_fare_policies,

        "additional_policy_notes": additional_policy_notes,

        "raw_policy_pages": [
            {
                "page_number": 2,
                "rows": page_two
            },
            {
                "page_number": 3,
                "rows": page_three
            }
        ],

        "extraction_method": "alliance_air_structured_tariff",

        "structural_validation_status": "PENDING",

        "verification_status": "PENDING",

        "retrieval_eligible": False
    }


# Validate airport taxes and promotional fares
def validate_initial_data(data):

    taxes = data["airport_taxes"]

    promotions = data["promotional_fares"]

    chandigarh = [
        record
        for record in taxes
        if record["station"] == "Chandigarh"
    ]

    checks = {
        "total_pages": (
            data["total_pages"] == 3
        ),

        "promotional_fare_count": (
            len(promotions) == 14
        ),

        "promotional_serials": (
            [
                record["serial_number"]
                for record in promotions
            ] == list(range(1, 15))
        ),

        "promotional_fares_historical": all(
            record["policy_status"] == "HISTORICAL"
            and record["is_live_price"] is False
            and record["effective_from"] == "2026-04-01"
            and record["effective_to"] == "2026-06-30"
            for record in promotions
        ),

        "normal_airport_tax_count": (
            data["normal_airport_tax_count"] == 69
        ),

        "total_airport_tax_count": (
            len(taxes) == 71
        ),

        "airport_tax_serials": (
            [
                record["serial_number"]
                for record in taxes
            ] == list(range(1, 72))
        ),

        "chandigarh_record_count": (
            len(chandigarh) == 2
            and data["chandigarh_tax_count"] == 2
        ),

        "chandigarh_serial_numbers": (
            [
                record["serial_number"]
                for record in chandigarh
            ] == [13, 14]
        ),

        "chandigarh_distance_conditions": (
            [
                record["distance_condition"]
                for record in chandigarh
            ] == [
                "Upto 306kms",
                "More than 306kms"
            ]
        ),

        "chandigarh_udf_values": (
            [
                record["user_development_fee"]
                for record in chandigarh
            ] == ["378", "856"]
        ),

        "chandigarh_other_fee_values": all(
            record["arrival_udf"] == "-"
            and record["development_fee"] == "-"
            and record["cute_fee"] == "105"
            and record["passenger_service_fee"] == "-"
            and record["aviation_security_fee"] == "236"
            and record["gst"] == "5.00%"
            for record in chandigarh
        ),

        "airport_fee_formats": all(
            is_fee_value(record[field])
            for record in taxes
            for field in FEE_FIELDS
        ),

        "airport_gst_values": all(
            record["gst"] in ["0.00%", "5.00%"]
            for record in taxes
        ),

        "tax_remarks_count": (
            len(data["tax_remarks"]) == 7
        ),

        "chandigarh_raw_rows_preserved": (
            len(data["chandigarh_raw_rows"]) == 6
        ),

        "fare_policy_rows_preserved": (
            len(
                data["fare_policies"]["revised_policy"]["rows"]
            ) == 28
            and len(
                data["fare_policies"]["historical_policy"]["rows"]
            ) == 29
            and len(
                data["fare_policies"]["additional_notes"]
            ) == 14
        ),

        "retrieval_disabled": (
            data["retrieval_eligible"] is False
            and all(
                record["retrieval_eligible"] is False
                for record in taxes
                + promotions
                + data["tax_remarks"]
            )
            and data["fare_policies"]["revised_policy"][
                "retrieval_eligible"
            ] is False
            and data["fare_policies"]["historical_policy"][
                "retrieval_eligible"
            ] is False
        )
    }

    return checks


# Validate complete structured tariff data
def validate_tariff_data(data):

    checks = validate_initial_data(data)

    revised = data["revised_fare_policies"]

    historical = data["historical_fare_policies"]

    policies = revised + historical

    notes = data["additional_policy_notes"]

    expected_families = [
        "Super Saver",
        "Value",
        "Flexible"
    ]

    expected_rbd_codes = [
        [
            "EE", "E", "SS", "S",
            "TT", "T", "UU", "U",
            "LL", "L", "GG", "G",
            "WW", "W", "VV", "V",
            "QQ", "Q", "KK", "K"
        ],
        ["HH", "H", "MM", "M", "BB", "B"],
        ["YY", "Y"]
    ]

    # Validate fare-family counts and identities
    checks["revised_fare_family_count"] = (
        len(revised) == 3
    )

    checks["historical_fare_family_count"] = (
        len(historical) == 3
    )

    checks["fare_family_names"] = (
        [
            record["fare_family"]
            for record in revised
        ] == expected_families
        and [
            record["fare_family"]
            for record in historical
        ] == expected_families
    )

    checks["rbd_codes"] = (
        [
            record["rbd_codes"]
            for record in revised
        ] == expected_rbd_codes
        and [
            record["rbd_codes"]
            for record in historical
        ] == expected_rbd_codes
    )

    # Validate policy validity periods
    checks["revised_effective_dates"] = all(
        record["effective_from"] == "2026-03-26"
        and record["effective_to"] is None
        and record["policy_status"] == "LATEST_IN_DOCUMENT"
        for record in revised
    )

    checks["historical_effective_dates"] = all(
        record["effective_from"] == "2025-08-01"
        and record["effective_to"] == "2026-03-25"
        and record["policy_status"] == "HISTORICAL"
        for record in historical
    )

    # Validate free-change and cancellation windows
    checks["revised_free_windows"] = all(
        record["free_change_window_hours"] == 48
        and record["free_cancellation_window_hours"] == 48
        for record in revised
    )

    checks["historical_free_windows"] = all(
        record["free_change_window_hours"] == 24
        and record["free_cancellation_window_hours"] == 24
        for record in historical
    )

    checks["minimum_advance_booking"] = all(
        record["minimum_advance_booking_days"] == 7
        and "at least 7 days" in record["free_change_condition"]
        and "at least 7 days" in record[
            "free_cancellation_condition"
        ]
        for record in policies
    )

    checks["free_window_fees"] = all(
        record["free_change_fee"] == "NIL"
        and record["free_cancellation_fee"] == "NIL"
        for record in policies
    )

    # Validate change fee amounts and conditions
    checks["change_fee_values"] = all(
        (
            record["change_fee_0_3_days"] == "NIL"
            and record["change_fee_4_plus_days"] == "NIL"
        )
        if record["fare_family"] == "Flexible"
        else (
            "3000" in record["change_fee_0_3_days"]
            and "basic fare" in record["change_fee_0_3_days"]
            and "fare difference" in record["change_fee_0_3_days"]
            and "whichever is lower" in record[
                "change_fee_0_3_days"
            ]
            and record["change_fee_0_3_days"]
            == record["change_fee_4_plus_days"]
        )
        for record in policies
    )

    # Validate cancellation fee amounts and conditions
    checks["cancellation_0_3_values"] = all(
        "4000" in record["cancellation_fee_0_3_days"]
        and "basic fare" in record["cancellation_fee_0_3_days"]
        and "whichever is lower" in record[
            "cancellation_fee_0_3_days"
        ]
        for record in policies
    )

    checks["cancellation_4_plus_values"] = all(
        record["cancellation_fee_4_plus_days"] == "NIL"
        if record["fare_family"] == "Flexible"
        else (
            "3500" in record["cancellation_fee_4_plus_days"]
            and "basic fare" in record[
                "cancellation_fee_4_plus_days"
            ]
            and "whichever is lower" in record[
                "cancellation_fee_4_plus_days"
            ]
        )
        for record in policies
    )

    # Validate cutoff and no-show policies
    checks["cutoff_conditions"] = all(
        record["change_cancellation_cutoff_hours"] == 2
        and "2 hours before the departure" in record[
            "change_cancellation_cutoff_text"
        ]
        and "no show charges will apply" in record[
            "change_cancellation_cutoff_text"
        ]
        for record in policies
    )

    checks["no_show_refunds"] = all(
        record["no_show_refund"] == "Only taxes refundable"
        for record in policies
    )

    # Validate additional policy notes
    checks["additional_policy_note_count"] = (
        len(notes) == 5
    )

    note_map = {
        record["section_title"]: record["text"]
        for record in notes
    }

    checks["cancellation_limit_preserved"] = (
        "basic fare plus fuel charge"
        in note_map.get("Cancellation Charge Limit", "")
    )

    checks["general_fee_conditions_preserved"] = all(
        phrase in note_map.get("General Fee Conditions", "")
        for phrase in [
            "per coupon",
            "Basic Fare will be forfeited",
            "difference of fare",
            "Concessionary Fares"
        ]
    )

    checks["flight_disruption_rules_preserved"] = all(
        phrase in note_map.get("Flight Disruption Rules", "")
        for phrase in [
            "a)",
            "b)",
            "c)",
            "d)",
            "No Refund",
            "Full amount to be refunded",
            "Refund of Basic fare",
            "Full refund"
        ]
    )

    checks["infant_policy_preserved"] = (
        "No Re-validation or Cancellation Fee"
        in note_map.get("Infant Ticket Fee Rules", "")
    )

    checks["update_date_preserved"] = (
        data["document_updated_date"] == "2026-04-02"
        and "02APR26" in note_map.get(
            "Tariff Disclaimer and Update Date",
            ""
        )
    )

    checks["raw_policy_pages_preserved"] = (
        [
            page["page_number"]
            for page in data["raw_policy_pages"]
        ] == [2, 3]
        and all(
            page["rows"]
            for page in data["raw_policy_pages"]
        )
    )

    checks["static_fare_page_excluded"] = (
        data["excluded_static_fare_pages"] == [1]
        and data["static_fares_preserved_in_original_pdf"] is True
    )

    checks["new_records_retrieval_disabled"] = all(
        record["retrieval_eligible"] is False
        and record["verification_status"] == "PENDING"
        for record in policies + notes
    )

    return checks


# Test complete structured extraction
def main():

    metadata = find_tariff_metadata()

    data = extract_tariff_document(metadata)

    checks = validate_tariff_data(data)

    data["validation_checks"] = checks

    data["structural_validation_status"] = (
        "PASS"
        if all(checks.values())
        else "FAIL"
    )

    print("\n--- ALLIANCE AIR EXTRACTION ---")

    print("Document:", data["filename"])

    print("Total pages:", data["total_pages"])

    print(
        "Promotional fares:",
        len(data["promotional_fares"])
    )

    print(
        "Airport tax records:",
        len(data["airport_taxes"])
    )

    print(
        "Chandigarh records:",
        data["chandigarh_tax_count"]
    )

    print(
        "Tax remarks:",
        len(data["tax_remarks"])
    )

    print(
        "Revised fare families:",
        len(data["revised_fare_policies"])
    )

    print(
        "Historical fare families:",
        len(data["historical_fare_policies"])
    )

    print(
        "Additional policy notes:",
        len(data["additional_policy_notes"])
    )

    # Display revised fare-family records
    print("\n--- REVISED FARE POLICIES ---")

    for record in data["revised_fare_policies"]:

        print(
            json.dumps(
                record,
                indent=2,
                ensure_ascii=False
            )
        )

    # Display historical fare-family records
    print("\n--- HISTORICAL FARE POLICIES ---")

    for record in data["historical_fare_policies"]:

        print(
            json.dumps(
                record,
                indent=2,
                ensure_ascii=False
            )
        )

    # Display additional policy notes
    print("\n--- ADDITIONAL POLICY NOTES ---")

    for record in data["additional_policy_notes"]:

        print("\n" + record["section_title"])

        print(record["text"])

    # Display complete validation results
    print("\n--- STRUCTURAL VALIDATION ---")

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

    print("Policy verification: PENDING")

    print("Retrieval eligible:", data["retrieval_eligible"])

    print("No JSON files were saved.")

    if not all(checks.values()):

        raise ValueError(
            "Alliance Air structural validation failed"
        )


if __name__ == "__main__":

    main()
