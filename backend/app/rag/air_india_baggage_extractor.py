import json
import re
import hashlib

from backend.app.rag.config import DATA_DIR


# Structured table input directory
INPUT_DIR = (
    DATA_DIR
    / "structured_html_tables"
    / "Air_India"
)


# Parse baggage allowance without guessing missing values
def parse_allowance(value):

    result = {
        "original_value": value,
        "allowance_type": None,
        "weight_kg": None,
        "weight_lb": None,
        "piece_count": None,
        "value_status": "REVIEW_REQUIRED"
    }

    if value is None:

        result["value_status"] = "MISSING"
        return result

    if not value.strip():

        result["value_status"] = "EMPTY"
        return result

    if value.strip() == "-":

        result["value_status"] = "DASH_UNINTERPRETED"
        return result

    if value.strip().lower() == "nil":

        result["value_status"] = "EXPLICIT_NIL"
        return result

    # Extract weight values
    kg = re.search(
        r"(\d+(?:\.\d+)?)\s*kg",
        value,
        re.IGNORECASE
    )

    lb = re.search(
        r"(\d+(?:\.\d+)?)\s*\.?\s*lb",
        value,
        re.IGNORECASE
    )

    if kg:

        result["weight_kg"] = float(kg.group(1))

    if lb:

        result["weight_lb"] = float(lb.group(1))

    # Distinguish piece and weight concepts
    if re.search(r"\bone piece\b", value, re.I):

        result["allowance_type"] = "piece"
        result["piece_count"] = 1

    elif re.search(r"\btwo pieces\b", value, re.I):

        result["allowance_type"] = "piece"
        result["piece_count"] = 2

    elif kg:

        result["allowance_type"] = "weight"

    if kg:

        result["value_status"] = "PARSED"

    return result


# Parse monetary values
def parse_charge(value, currency=None):

    result = {
        "original_value": value,
        "currency": currency,
        "amount": None,
        "value_status": "REVIEW_REQUIRED"
    }

    if value is None:

        result["value_status"] = "MISSING"
        return result

    if not value.strip():

        result["value_status"] = "EMPTY"
        return result

    if value.strip() == "-":

        result["value_status"] = "DASH_UNINTERPRETED"
        return result

    currency_match = re.search(
        r"\b(INR|USD|CAD)\b",
        value
    )

    if currency_match:

        result["currency"] = currency_match.group(1)

    amount_match = re.search(
        r"\d[\d,]*(?:\.\d+)?",
        value
    )

    if amount_match:

        result["amount"] = float(
            amount_match.group().replace(",", "")
        )

    if result["amount"] is not None:

        if result["currency"]:

            result["value_status"] = "PARSED"

        else:

            result["value_status"] = "CURRENCY_UNRESOLVED"

    return result


# Create source cell references
def get_cell_reference(table, row, column):

    cell = table["expanded_grid"][row - 1][column - 1]

    if cell is None:

        return {
            "row": row,
            "column": column,
            "cell_id": None,
            "text": None,
            "missing": True
        }

    return {
        "row": row,
        "column": column,
        "cell_id": cell["cell_id"],
        "source_row": cell["source_row"],
        "source_column": cell["source_column"],
        "text": cell["text"],
        "rowspan": cell["rowspan"],
        "colspan": cell["colspan"],
        "links": cell["links"],
        "missing": False
    }


# Create a traceable policy candidate record
def create_policy_record(
    document,
    table,
    policy_type,
    row,
    column,
    fields,
    source_positions,
    review_flags=None
):

    record_id = hashlib.sha256(
        (
            f"{table['record_id']}:"
            f"{policy_type}:{row}:{column}"
        ).encode("utf-8")
    ).hexdigest()

    flags = list(
        dict.fromkeys(
            table["review_flags"]
            + (review_flags or [])
        )
    )

    return {
        "record_id": record_id,
        "airline": document["airline"],
        "category": document["category"],
        "document_id": document["document_id"],
        "filename": document["filename"],
        "file_hash": document["file_hash"],
        "source_url": document.get("source_url"),
        "candidate_source_url": document.get(
            "candidate_source_url"
        ),
        "source_verification": document.get(
            "source_verification"
        ),
        "source_dataset_hash": document.get(
            "source_dataset_hash"
        ),
        "source_table_id": table["record_id"],
        "source_table": table["table_index"],
        "source_heading": table["heading"],
        "source_row": row,
        "source_column": column,
        "source_cells": [
            get_cell_reference(table, r, c)
            for r, c in source_positions
        ],
        "policy_type": policy_type,
        "structured_fields": fields,
        "review_flags": flags,
        "conditions": [],
        "conditions_status": "PENDING_CONTEXT_REVIEW",
        "verification_status": "PENDING",
        "retrieval_eligible": False,
        "requires_semantic_review": True
    }


# Extract cabin baggage policies
def extract_cabin_policies(document):

    records = []

    table = document["tables"][0]

    grid = table["text_grid"]

    assert grid[0] == [
        "Class of travel",
        "Premium Economy and Economy",
        "First and Business Class"
    ]

    assert grid[1][0] == "Maximum weight"

    assert grid[2][0] == "Size limitations"

    for column in (2, 3):

        fields = {
            "cabin_class": grid[0][column - 1],
            "weight": parse_allowance(
                grid[1][column - 1]
            ),
            "dimensions_text": grid[2][column - 1]
        }

        records.append(
            create_policy_record(
                document,
                table,
                "cabin_baggage",
                2,
                column,
                fields,
                [
                    (1, column),
                    (2, 1),
                    (2, column),
                    (3, 1),
                    (3, column)
                ]
            )
        )

    return records


# Extract checked baggage policies
def extract_checked_policies(document):

    records = []

    for table in document["tables"]:

        index = table["table_index"]

        grid = table["text_grid"]

        # Domestic fare-wise allowance
        if index == 1:

            assert grid[0] == [
                "Cabin Class",
                "Brand",
                "Baggage"
            ]

            for row in range(2, len(grid) + 1):

                cabin, brand, value = grid[row - 1]

                fields = {
                    "travel_scope": "domestic",
                    "cabin_class": cabin,
                    "fare_brand": brand,
                    "allowance": parse_allowance(value)
                }

                flags = []

                if "*" in cabin:

                    flags.append(
                        "FOOTNOTE_REVIEW_REQUIRED"
                    )

                records.append(
                    create_policy_record(
                        document,
                        table,
                        "checked_baggage_allowance",
                        row,
                        3,
                        fields,
                        [(row, c) for c in range(1, 4)],
                        flags
                    )
                )

        # International fare-wise allowance
        elif index == 3:

            assert grid[1] == [
                "From", "To", "Value", "Classic",
                "Flex", "Value", "Flex",
                "Value", "Flex", "First"
            ]

            for row in range(3, len(grid) + 1):

                values = grid[row - 1]

                # Preserve incomplete origin-only row
                if values[1] is None:

                    records.append(
                        create_policy_record(
                            document,
                            table,
                            "unresolved_table_row",
                            row,
                            1,
                            {"original_row": values},
                            [(row, c) for c in range(1, 11)],
                            ["INCOMPLETE_ORIGIN_ONLY_ROW"]
                        )
                    )

                    continue

                for column in range(3, 11):

                    value = values[column - 1]

                    fields = {
                        "travel_scope": "international",
                        "origin": values[0],
                        "destination": values[1],
                        "cabin_class": grid[0][column - 1],
                        "fare_brand": grid[1][column - 1],
                        "allowance": parse_allowance(value)
                    }

                    flags = []

                    if value == "":

                        flags.append(
                            "ALLOWANCE_NOT_SPECIFIED"
                        )

                    records.append(
                        create_policy_record(
                            document,
                            table,
                            "checked_baggage_allowance",
                            row,
                            column,
                            fields,
                            [
                                (1, column),
                                (2, column),
                                (row, 1),
                                (row, 2),
                                (row, column)
                            ],
                            flags
                        )
                    )

        # Dimension and piece concept rules
        elif index in (2, 4):

            for row in range(2, len(grid) + 1):

                values = grid[row - 1]

                fields = {
                    "travel_scope": (
                        "domestic"
                        if index == 2
                        else "international"
                    ),
                    "cabin_class": values[0],
                    "dimensions_text": values[1]
                }

                if index == 4:

                    fields["maximum_weight_per_piece"] = (
                        parse_allowance(values[2])
                    )

                records.append(
                    create_policy_record(
                        document,
                        table,
                        "checked_baggage_dimensions",
                        row,
                        2,
                        fields,
                        [
                            (row, c)
                            for c in range(
                                1, len(values) + 1
                            )
                        ]
                    )
                )

        # Maharaja Club additional allowance
        elif index == 5:

            for row in range(2, len(grid) + 1):

                values = grid[row - 1]

                fields = {
                    "membership_tier": values[0],
                    "piece_concept_allowance": (
                        parse_allowance(values[1])
                    ),
                    "weight_concept_allowance": (
                        parse_allowance(values[2])
                    )
                }

                records.append(
                    create_policy_record(
                        document,
                        table,
                        "membership_baggage_allowance",
                        row,
                        2,
                        fields,
                        [(row, c) for c in range(1, 4)]
                    )
                )

        # Codeshare operating carrier references
        elif index == 6:

            for row in range(1, len(grid) + 1):

                values = grid[row - 1]

                fields = {
                    "operating_carrier": values[0],
                    "route_description": values[1],
                    "reference_text": values[2]
                }

                records.append(
                    create_policy_record(
                        document,
                        table,
                        "codeshare_baggage_reference",
                        row,
                        3,
                        fields,
                        [(row, c) for c in range(1, 4)],
                        ["OPERATING_CARRIER_POLICY_REQUIRED"]
                    )
                )

        else:

            raise ValueError(
                f"Unexpected checked baggage table: {index}"
            )

    return records


# Extract excess baggage policies
def extract_excess_policies(document):

    records = []

    for table in document["tables"]:

        index = table["table_index"]

        grid = table["text_grid"]

        # Domestic excess weight charges
        if index == 1:

            values = grid[1]

            fields = {
                "travel_scope": "domestic",
                "origin": values[0],
                "destination": values[1],
                "charge": parse_charge(values[2]),
                "charge_unit": "per_kg"
            }

            records.append(
                create_policy_record(
                    document,
                    table,
                    "excess_weight_charge",
                    2,
                    3,
                    fields,
                    [(2, c) for c in range(1, 4)]
                )
            )

        # Route-specific charge tables
        elif index in (2, 4, 6):

            policy_types = {
                2: "excess_weight_charge",
                4: "extra_piece_charge",
                6: "heavy_piece_charge"
            }

            for row in range(2, len(grid) + 1):

                region, origin, destination, currency, value = (
                    grid[row - 1]
                )

                fields = {
                    "travel_scope": "international",
                    "region": region,
                    "origin": origin,
                    "destination": destination,
                    "charge": parse_charge(value, currency),
                    "charge_unit_text": grid[0][4]
                }

                flags = []

                if index == 2:

                    fields["charge_unit"] = None

                    flags.append(
                        "KG_LB_UNIT_REVIEW_REQUIRED"
                    )

                elif index == 4:

                    fields["charge_unit"] = "per_piece"
                    fields["weight_band_text"] = "0–23 kg"

                elif index == 6:

                    fields["charge_unit"] = None
                    fields["weight_band_text"] = "23–32 kg"

                    flags.append(
                        "WEIGHT_BOUNDARY_REVIEW_REQUIRED"
                    )

                records.append(
                    create_policy_record(
                        document,
                        table,
                        policy_types[index],
                        row,
                        5,
                        fields,
                        [(row, c) for c in range(1, 6)]
                        + [(1, 5)],
                        flags
                    )
                )

        # International zone-based charge matrices
        elif index in (3, 5, 7):

            policy_types = {
                3: "excess_weight_charge",
                5: "extra_piece_charge",
                7: "heavy_piece_charge"
            }

            for row in range(2, len(grid) + 1):

                for column in range(2, len(grid[0]) + 1):

                    value = grid[row - 1][column - 1]

                    fields = {
                        "travel_scope": "international_outside_india",
                        "origin_zone": grid[row - 1][0],
                        "destination_zone": grid[0][column - 1],
                        "charge": parse_charge(value),
                        "charge_unit": None
                    }

                    flags = [
                        "MATRIX_APPLICABILITY_REVIEW_REQUIRED"
                    ]

                    if value == "-":

                        flags.append("DASH_UNINTERPRETED")

                    if index == 3:

                        flags.append(
                            "CURRENCY_AND_UNIT_REVIEW_REQUIRED"
                        )

                    elif index == 5:

                        fields["weight_band_text"] = "0–23 kg"

                    elif index == 7:

                        fields["weight_band_text"] = "23–32 kg"

                        flags.append(
                            "WEIGHT_BOUNDARY_REVIEW_REQUIRED"
                        )

                    records.append(
                        create_policy_record(
                            document,
                            table,
                            policy_types[index],
                            row,
                            column,
                            fields,
                            [
                                (1, column),
                                (row, 1),
                                (row, column)
                            ],
                            flags
                        )
                    )

        # Oversized baggage charges
        elif index in (8, 9, 10):

            scopes = {
                8: "domestic",
                9: "international_to_or_from_india",
                10: "international_outside_india"
            }

            for column in range(2, len(grid[0]) + 1):

                fields = {
                    "travel_scope": scopes[index],
                    "route_group": grid[1][0],
                    "destination_group": (
                        grid[0][column - 1]
                        if index != 8
                        else None
                    ),
                    "charge": parse_charge(
                        grid[1][column - 1]
                    ),
                    "charge_unit": "per_item_or_piece"
                }

                records.append(
                    create_policy_record(
                        document,
                        table,
                        "oversized_baggage_charge",
                        2,
                        column,
                        fields,
                        [
                            (1, column),
                            (2, 1),
                            (2, column)
                        ],
                        [
                            "MANUALLY_MAPPED_HEADER",
                            "SIZE_THRESHOLD_REVIEW_REQUIRED"
                        ]
                    )
                )

        # Airline-defined zone classification
        elif index == 11:

            for row in range(2, len(grid) + 1):

                values = grid[row - 1]

                fields = {
                    "zone": values[0],
                    "included_regions_text": values[1]
                }

                records.append(
                    create_policy_record(
                        document,
                        table,
                        "baggage_zone_classification",
                        row,
                        2,
                        fields,
                        [(row, 1), (row, 2)]
                    )
                )

        else:

            raise ValueError(
                f"Unexpected excess baggage table: {index}"
            )

    return records


# Load and extract all Air India baggage candidates
def extract_air_india_baggage_policies():

    expected = {
        "Air_India_Baggage_Cabin.html": 1,
        "Air_India_Baggage_Checked.html": 6,
        "Air_India_Baggage_Excess.html": 11
    }

    documents = {}

    for path in INPUT_DIR.glob("*.json"):

        document = json.loads(
            path.read_text(encoding="utf-8")
        )

        filename = document["filename"]

        if filename not in expected:

            continue

        if filename in documents:

            raise ValueError(
                f"Duplicate document: {filename}"
            )

        assert document["airline"] == "Air_India"

        assert document["table_count"] == expected[filename]

        assert document["structural_validation_status"] == "PASS"

        assert document["verification_status"] == "PENDING"

        assert document["retrieval_eligible"] is False

        documents[filename] = document

    assert set(documents) == set(expected)

    records = []

    records.extend(
        extract_cabin_policies(
            documents["Air_India_Baggage_Cabin.html"]
        )
    )

    records.extend(
        extract_checked_policies(
            documents["Air_India_Baggage_Checked.html"]
        )
    )

    records.extend(
        extract_excess_policies(
            documents["Air_India_Baggage_Excess.html"]
        )
    )

    # Validate unique policy record IDs
    record_ids = [
        record["record_id"]
        for record in records
    ]

    assert len(record_ids) == len(set(record_ids))

    # Prevent unverified records from retrieval
    for record in records:

        assert record["verification_status"] == "PENDING"

        assert record["retrieval_eligible"] is False

        assert record["source_cells"]

    return records