
import json
import re
import hashlib

from pathlib import Path
from pypdf import PdfReader
from bs4 import BeautifulSoup

from backend.app.rag.config import (
    DATA_DIR,
    EXTRACTED_DIR,
    METADATA_DIR
)


STRUCTURED_TARIFF_DIR = DATA_DIR / "structured_tariffs"

TARIFF_FILENAME = "IndiGo_Tariff_Sheet_2026.pdf"

AIR_INDIA_TARIFF_FILENAME = "Air_India_Tariff_Sheet_2026.pdf"

ALLIANCE_AIR_TARIFF_FILENAME = "Alliance_Air_Domestic_Tariff_Sheet_2026.pdf"

FLY91_TARIFF_FILENAME = "Fly91_Tariff_Sheet.pdf"

AIR_INDIA_EXPRESS_FEES_FILENAME = "Air_India_Express_Fees_and_Charges.pdf"


# Normalize extracted text
def normalize_text(text):

    text = text.replace("\xa0", " ")

    text = re.sub(r"[ \t]+", " ", text)

    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


# Calculate original file hash
def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for block in iter(
            lambda: file.read(65536),
            b""
        ):

            sha256.update(block)

    return sha256.hexdigest()


# Save JSON safely
def save_json(output_path, data):

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = output_path.with_suffix(".tmp")

    with open(
        temporary_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False
        )

    temporary_path.replace(output_path)


# Identify IndiGo structured tariff
def is_structured_tariff(metadata):

    return (
        metadata.get("filename") == TARIFF_FILENAME
        and metadata.get("airline") == "IndiGo"
        and metadata.get("category") == "cancellation_refund"
    )


# Identify Air India structured tariff
def is_air_india_tariff(metadata):

    return (
        metadata.get("filename") == AIR_INDIA_TARIFF_FILENAME
        and metadata.get("airline") == "Air_India"
        and metadata.get("category") == "cancellation_refund"
    )


# Identify Alliance Air structured tariff
def is_alliance_air_tariff(metadata):

    return (
        metadata.get("filename") == ALLIANCE_AIR_TARIFF_FILENAME
        and metadata.get("airline") == "Alliance_Air"
        and metadata.get("category") == "cancellation_refund"
    )


# Identify Fly91 structured tariff
def is_fly91_tariff(metadata):

    return (
        metadata.get("filename") == FLY91_TARIFF_FILENAME
        and metadata.get("airline") == "Fly91"
        and metadata.get("category") == "cancellation_refund"
    )


# Identify Air India Express structured fees
def is_air_india_express_fees(metadata):

    return (
        metadata.get("filename") == AIR_INDIA_EXPRESS_FEES_FILENAME
        and metadata.get("airline") == "Air_India_Express"
        and metadata.get("category") == "cancellation_refund"
    )


# Load and verify saved structured tariff data
def load_structured_tariff(metadata):

    document_id = metadata["document_id"]

    file_path = Path(metadata["file_path"])

    structured_path = (
        STRUCTURED_TARIFF_DIR
        / metadata["airline"]
        / f"{document_id}.json"
    )

    if not structured_path.is_file():

        raise FileNotFoundError(
            f"Structured tariff data not found: {structured_path}"
        )

    tariff_data = json.loads(
        structured_path.read_text(encoding="utf-8")
    )

    # Verify document identity
    for field in [
        "document_id",
        "filename",
        "airline",
        "category",
        "file_hash"
    ]:

        if tariff_data.get(field) != metadata.get(field):

            raise ValueError(
                f"Structured tariff metadata mismatch: {field}"
            )

    # Verify original PDF integrity
    if calculate_file_hash(file_path) != metadata["file_hash"]:

        raise ValueError(
            "Original tariff PDF hash mismatch"
        )

    # Verify structural validation status
    if tariff_data.get("structural_validation_status") != "PASS":

        raise ValueError(
            "Structured tariff validation not passed"
        )

    return tariff_data, structured_path


# Create a structured policy section
def create_section(
    page_number,
    section_title,
    content_type,
    text,
    **extra_fields
):

    text = normalize_text(text)

    if not text:

        raise ValueError(
            "Empty structured policy section"
        )

    return {
        "page_number": page_number,
        "section_title": section_title,
        "content_type": content_type,
        **extra_fields,
        "text": text,
        "character_count": len(text),
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }


# Extract IndiGo structured tariff policies
def extract_structured_tariff(metadata):

    tariff_data, structured_path = (
        load_structured_tariff(metadata)
    )

    checks = tariff_data.get(
        "structural_validation",
        {}
    )

    if not checks or not all(
        value is True
        for value in checks.values()
    ):

        raise ValueError(
            "IndiGo structural validation failed"
        )

    # Validate expected record counts
    expected_counts = {
        "fare_records": 11824,
        "policy_notes": 18,
        "airport_taxes": 102,
        "fuel_charges": 5,
        "page_sections": 84
    }

    for field, expected_count in expected_counts.items():

        actual_count = len(
            tariff_data.get(field, [])
        )

        if actual_count != expected_count:

            raise ValueError(
                f"Unexpected {field} count: {actual_count}"
            )

    sections = []

    # Extract tariff policy notes
    for note in tariff_data["policy_notes"]:

        text = (
            f"IndiGo Tariff Policy Note "
            f"{note['note_number']}\n"
            f"{note['text']}"
        )

        sections.append(
            create_section(
                page_number=note["page_number"],
                section_title="Tariff Policy Notes",
                content_type="policy_note",
                text=text,
                note_number=note["note_number"]
            )
        )

    # Extract airport taxes
    for tax in tariff_data["airport_taxes"]:

        text = (
            f"IndiGo Airport Taxes - Station: "
            f"{tax['station']}\n"
            f"Aviation Security Fee (ASF): "
            f"{tax['ASF']}\n"
            f"CUTE Charge (PHF): "
            f"{tax['PHF']}\n"
            f"User Development Fee (UDF): "
            f"{tax['UDF']}\n"
            f"Regional Connectivity Fee (RCF): "
            f"{tax['RCF']}\n"
            f"Passenger Service Fee (PSF): "
            f"{tax['PSF']}\n"
            f"Goods and Services Tax (GST): "
            f"{tax['GST']}"
        )

        sections.append(
            create_section(
                page_number=tax["page_number"],
                section_title="Taxes: Table 1",
                content_type="airport_tax",
                text=text,
                station=tax["station"]
            )
        )

    # Extract fuel charges
    for charge in tariff_data["fuel_charges"]:

        text = (
            f"IndiGo Fuel Charge (YQ)\n"
            f"Distance range: "
            f"{charge['distance_range']}\n"
            f"Published fuel charge: "
            f"{charge['YQ']}\n"
            f"Applicable per passenger per flight leg "
            f"according to the tariff document."
        )

        sections.append(
            create_section(
                page_number=charge["page_number"],
                section_title="Taxes: Table 2",
                content_type="fuel_charge",
                text=text,
                distance_range=charge["distance_range"]
            )
        )

    # Validate final section count
    if len(sections) != 125:

        raise ValueError(
            "Unexpected IndiGo policy section count"
        )

    return {
        "title": Path(metadata["file_path"]).stem,
        "source_url": tariff_data.get("source_url"),
        "total_pages": tariff_data["total_pages"],
        "sections": sections,
        "extraction_method": "structured_tariff",
        "structured_data_path": str(
            structured_path.relative_to(DATA_DIR)
        ),
        "excluded_fare_records": len(
            tariff_data["fare_records"]
        ),
        "excluded_fare_pages": list(range(1, 82)),
        "included_policy_pages": [82, 83, 84],
        "structural_validation_status": "PASS"
    }


# Extract Air India structured tariff policies
def extract_air_india_structured_tariff(metadata):

    tariff_data, structured_path = (
        load_structured_tariff(metadata)
    )

    checks = tariff_data.get(
        "validation_checks",
        {}
    )

    if len(checks) != 19 or not all(
        value is True
        for value in checks.values()
    ):

        raise ValueError(
            "Air India structural validation failed"
        )

    # Revalidate structured records
    from backend.app.rag.air_india_tariff_extractor import (
        validate_tariff_data
    )

    current_checks = validate_tariff_data(
        tariff_data
    )

    if len(current_checks) != 19 or not all(
        value is True
        for value in current_checks.values()
    ):

        raise ValueError(
            "Air India record revalidation failed"
        )

    # Validate expected record counts
    expected_counts = {
        "airport_taxes": 47,
        "fuel_surcharges": 5,
        "fare_brand_policies": 9,
        "policy_notes": 7
    }

    for field, expected_count in expected_counts.items():

        actual_count = len(
            tariff_data.get(field, [])
        )

        if actual_count != expected_count:

            raise ValueError(
                f"Unexpected {field} count: {actual_count}"
            )

    # Validate document pages
    if tariff_data["total_pages"] != 7:

        raise ValueError(
            "Unexpected Air India page count"
        )

    if tariff_data["included_policy_pages"] != [2, 7]:

        raise ValueError(
            "Unexpected included policy pages"
        )

    if tariff_data["excluded_fare_pages"] != [3, 4, 5, 6]:

        raise ValueError(
            "Unexpected excluded fare pages"
        )

    sections = []

    updated_date = tariff_data.get(
        "document_updated_date"
    )

    # Extract airport taxes
    for tax in tariff_data["airport_taxes"]:

        text = (
            f"Air India Taxes, Fees and Charges\n"
            f"Tax code: {tax['tax_code']}\n"
            f"Description: {tax['description']}\n"
            f"From: {tax['from']}\n"
            f"To: {tax['to']}\n"
            f"Published amount: {tax['amount']}\n"
            f"Currency: {tax['currency']}\n"
            f"Remarks: {tax['remark']}\n"
            f"Document updated: {updated_date}"
        )

        sections.append(
            create_section(
                page_number=tax["page_number"],
                section_title=tax["section_title"],
                content_type="airport_tax",
                text=text,
                tax_code=tax["tax_code"],
                origin=tax["from"],
                destination=tax["to"],
                document_updated_date=updated_date
            )
        )

    # Extract fuel surcharges
    for charge in tariff_data["fuel_surcharges"]:

        text = (
            f"Air India Fuel Surcharge (YQ)\n"
            f"Distance band: "
            f"{charge['distance_band']}\n"
            f"Published amount: "
            f"{charge['amount']}\n"
            f"Currency: {charge['currency']}\n"
            f"Applicability: "
            f"{charge['applicability']}\n"
            f"Document updated: {updated_date}"
        )

        sections.append(
            create_section(
                page_number=charge["page_number"],
                section_title=charge["section_title"],
                content_type="fuel_surcharge",
                text=text,
                distance_band=charge["distance_band"],
                document_updated_date=updated_date
            )
        )

    # Extract fare-brand policies
    for policy in tariff_data["fare_brand_policies"]:

        change_fee = " / ".join(
            policy["change_fee"]
        )

        cancellation_fee = " / ".join(
            policy["cancellation_fee"]
        )

        text = (
            f"Air India Fare Brand Policy\n"
            f"Cabin class: {policy['cabin_class']}\n"
            f"Fare brand: {policy['fare_brand']}\n"
            f"Baggage allowance: "
            f"{policy['baggage_allowance']}\n"
            f"Change fee: {change_fee}\n"
            f"Cancellation fee: {cancellation_fee}\n"
            f"No-show refund: "
            f"{policy['no_show_refund']}\n"
            f"No-show change: "
            f"{policy['no_show_change']}\n"
            f"Currency: {policy['currency']}\n"
            f"Additional conditions and exceptions "
            f"are provided in the tariff policy notes.\n"
            f"Document updated: {updated_date}"
        )

        sections.append(
            create_section(
                page_number=policy["page_number"],
                section_title=policy["section_title"],
                content_type="fare_brand_policy",
                text=text,
                cabin_class=policy["cabin_class"],
                fare_brand=policy["fare_brand"],
                document_updated_date=updated_date
            )
        )

    # Extract additional policy notes
    for note in tariff_data["policy_notes"]:

        text = (
            f"Air India - {note['section_title']}\n"
            f"{note['text']}\n"
            f"Document updated: {updated_date}"
        )

        sections.append(
            create_section(
                page_number=note["page_number"],
                section_title=note["section_title"],
                content_type="policy_note",
                text=text,
                document_updated_date=updated_date
            )
        )

    # Validate final section count
    if len(sections) != 68:

        raise ValueError(
            "Unexpected Air India policy section count"
        )

    if any(
        section["page_number"] not in [2, 7]
        for section in sections
    ):

        raise ValueError(
            "Unexpected page in Air India policy sections"
        )

    return {
        "title": Path(metadata["file_path"]).stem,
        "source_url": tariff_data.get("source_url"),
        "total_pages": tariff_data["total_pages"],
        "sections": sections,
        "extraction_method": "air_india_structured_tariff",
        "structured_data_path": str(
            structured_path.relative_to(DATA_DIR)
        ),
        "document_updated_date": updated_date,
        "document_index_text": tariff_data.get(
            "document_index_text"
        ),
        "excluded_fare_records": None,
        "excluded_fare_pages": [3, 4, 5, 6],
        "included_policy_pages": [2, 7],
        "static_fares_extracted": False,
        "static_fares_preserved_in_original_pdf": True,
        "structural_validation_status": "PASS"
    }


# Extract Alliance Air structured tariff policies
def extract_alliance_air_structured_tariff(metadata):

    tariff_data, structured_path = (
        load_structured_tariff(metadata)
    )

    # Validate saved structural checks
    checks = tariff_data.get(
        "validation_checks",
        {}
    )

    if len(checks) != 42 or not all(
        value is True
        for value in checks.values()
    ):

        raise ValueError(
            "Alliance Air structural validation failed"
        )

    # Revalidate structured records
    from backend.app.rag.alliance_air_tariff_extractor import (
        validate_tariff_data
    )

    current_checks = validate_tariff_data(
        tariff_data
    )

    if len(current_checks) != 42 or not all(
        value is True
        for value in current_checks.values()
    ):

        raise ValueError(
            "Alliance Air record revalidation failed"
        )

    # Validate expected record counts
    expected_counts = {
        "airport_taxes": 71,
        "promotional_fares": 14,
        "tax_remarks": 7,
        "revised_fare_policies": 3,
        "historical_fare_policies": 3,
        "additional_policy_notes": 5
    }

    for field, expected_count in expected_counts.items():

        actual_count = len(
            tariff_data.get(field, [])
        )

        if actual_count != expected_count:

            raise ValueError(
                f"Unexpected {field} count: {actual_count}"
            )

    # Validate document pages
    if tariff_data["total_pages"] != 3:

        raise ValueError(
            "Unexpected Alliance Air page count"
        )

    if tariff_data["included_policy_pages"] != [2, 3]:

        raise ValueError(
            "Unexpected included policy pages"
        )

    if tariff_data["excluded_static_fare_pages"] != [1]:

        raise ValueError(
            "Unexpected excluded static fare pages"
        )

    sections = []

    updated_date = tariff_data.get(
        "document_updated_date"
    )

    # Extract airport-specific taxes
    for tax in tariff_data["airport_taxes"]:

        distance_condition = tax.get(
            "distance_condition"
        )

        text = (
            f"Alliance Air Domestic Airport Taxes\n"
            f"Station: {tax['station']}\n"
        )

        # Preserve distance-based tax conditions
        if distance_condition:

            text += (
                f"Distance condition: "
                f"{distance_condition}\n"
            )

        text += (
            f"Arrival UDF: "
            f"{tax['arrival_udf']}\n"
            f"Development Fee: "
            f"{tax['development_fee']}\n"
            f"CUTE Fee: "
            f"{tax['cute_fee']}\n"
            f"User Development Fee: "
            f"{tax['user_development_fee']}\n"
            f"Passenger Service Fee: "
            f"{tax['passenger_service_fee']}\n"
            f"Aviation Security Fee: "
            f"{tax['aviation_security_fee']}\n"
            f"Goods and Services Tax: "
            f"{tax['gst']}\n"
            f"Currency: {tax['currency']}\n"
            f"Additional conditions are provided "
            f"in the tariff tax remarks.\n"
            f"Document updated: {updated_date}"
        )

        sections.append(
            create_section(
                page_number=tax["page_number"],
                section_title=tax["section_title"],
                content_type="airport_tax",
                text=text,
                station=tax["station"],
                serial_number=tax["serial_number"],
                distance_condition=distance_condition,
                document_updated_date=updated_date
            )
        )

    # Extract tax remarks
    for note in tariff_data["tax_remarks"]:

        text = (
            f"Alliance Air - {note['section_title']}\n"
            f"{note['text']}\n"
            f"Document updated: {updated_date}"
        )

        sections.append(
            create_section(
                page_number=note["page_number"],
                section_title=note["section_title"],
                content_type="policy_note",
                text=text,
                document_updated_date=updated_date
            )
        )

    # Extract revised fare-family policies
    for policy in tariff_data["revised_fare_policies"]:

        if policy["policy_status"] != "LATEST_IN_DOCUMENT":

            raise ValueError(
                "Unexpected revised policy status"
            )

        if policy["effective_from"] != "2026-03-26":

            raise ValueError(
                "Unexpected revised policy date"
            )

        rbd_codes = ", ".join(
            policy["rbd_codes"]
        )

        text = (
            f"Alliance Air Revised Domestic Fare Rules\n"
            f"Fare family: "
            f"{policy['fare_family']}\n"
            f"RBD codes: {rbd_codes}\n"
            f"Effective from: "
            f"{policy['effective_from']}\n"
            f"Policy status: "
            f"{policy['policy_status']}\n"
            f"Currency: "
            f"{policy['currency']}\n"
            f"Fee applicability: "
            f"{policy['fee_applicability']}\n"
            f"Free-change window: "
            f"{policy['free_change_window_hours']} hours\n"
            f"Minimum advance booking: "
            f"{policy['minimum_advance_booking_days']} days\n"
            f"Free-change fee: "
            f"{policy['free_change_fee']}\n"
            f"Free-change condition: "
            f"{policy['free_change_condition']}\n"
            f"Change fee 0-3 days: "
            f"{policy['change_fee_0_3_days']}\n"
            f"Change fee 4+ days: "
            f"{policy['change_fee_4_plus_days']}\n"
            f"Free-cancellation window: "
            f"{policy['free_cancellation_window_hours']} hours\n"
            f"Free-cancellation fee: "
            f"{policy['free_cancellation_fee']}\n"
            f"Free-cancellation condition: "
            f"{policy['free_cancellation_condition']}\n"
            f"Cancellation fee 0-3 days: "
            f"{policy['cancellation_fee_0_3_days']}\n"
            f"Cancellation fee 4+ days: "
            f"{policy['cancellation_fee_4_plus_days']}\n"
            f"Change and cancellation cutoff: "
            f"{policy['change_cancellation_cutoff_hours']} hours\n"
            f"Cutoff conditions: "
            f"{policy['change_cancellation_cutoff_text']}\n"
            f"No-show refund: "
            f"{policy['no_show_refund']}\n"
            f"Additional conditions and exceptions "
            f"are provided in the tariff policy notes.\n"
            f"Document updated: {updated_date}"
        )

        sections.append(
            create_section(
                page_number=policy["page_number"],
                section_title=policy["section_title"],
                content_type="fare_family_policy",
                text=text,
                fare_family=policy["fare_family"],
                rbd_codes=policy["rbd_codes"],
                effective_from=policy["effective_from"],
                effective_to=policy["effective_to"],
                policy_status=policy["policy_status"],
                document_updated_date=updated_date
            )
        )

    # Extract additional policy notes
    for note in tariff_data["additional_policy_notes"]:

        text = (
            f"Alliance Air - {note['section_title']}\n"
            f"{note['text']}\n"
            f"Document updated: {updated_date}"
        )

        sections.append(
            create_section(
                page_number=note["page_number"],
                section_title=note["section_title"],
                content_type="policy_note",
                text=text,
                document_updated_date=updated_date
            )
        )

    # Validate final policy section count
    if len(sections) != 86:

        raise ValueError(
            "Unexpected Alliance Air policy section count"
        )

    # Validate policy page numbers
    if any(
        section["page_number"] not in [2, 3]
        for section in sections
    ):

        raise ValueError(
            "Unexpected Alliance Air policy page"
        )

    # Prevent historical policies from entering policy sections
    if any(
        section.get("policy_status") == "HISTORICAL"
        for section in sections
    ):

        raise ValueError(
            "Historical policy found in policy sections"
        )

    # Keep unverified policies disabled for retrieval
    if any(
        section["retrieval_eligible"] is not False
        for section in sections
    ):

        raise ValueError(
            "Unverified policy marked retrieval eligible"
        )

    return {
        "title": Path(metadata["file_path"]).stem,

        "source_url": tariff_data.get("source_url"),

        "total_pages": tariff_data["total_pages"],

        "sections": sections,

        "extraction_method": "alliance_air_structured_tariff",

        "structured_data_path": str(
            structured_path.relative_to(DATA_DIR)
        ),

        "document_updated_date": updated_date,

        "excluded_fare_records": None,

        "excluded_fare_pages": [1],

        "included_policy_pages": [2, 3],

        "excluded_promotional_fare_records": len(
            tariff_data["promotional_fares"]
        ),

        "excluded_historical_policy_records": len(
            tariff_data["historical_fare_policies"]
        ),

        "static_fares_extracted": False,

        "static_fares_preserved_in_original_pdf": True,

        "historical_records_preserved_in_structured_json": True,

        "structural_validation_status": "PASS"
    }


# Extract Fly91 structured tariff policies
def extract_fly91_structured_tariff(metadata):

    tariff_data, structured_path = (
        load_structured_tariff(metadata)
    )

    # Validate saved structural checks
    checks = tariff_data.get(
        "validation_checks",
        {}
    )

    if len(checks) != 54 or not all(
        value is True
        for value in checks.values()
    ):

        raise ValueError(
            "Fly91 structural validation failed"
        )

    # Revalidate saved structured records
    from backend.app.rag.fly91_tariff_extractor import (
        validate_tariff_data
    )

    current_checks = validate_tariff_data(
        tariff_data
    )

    if current_checks != checks or not all(
        value is True
        for value in current_checks.values()
    ):

        raise ValueError(
            "Fly91 record revalidation failed"
        )

    # Validate expected record counts
    expected_counts = {
        "static_fares": 54,
        "airport_taxes": 13,
        "ancillary_charges": 8,
        "policy_notes": 11
    }

    for field, expected_count in expected_counts.items():

        actual_count = len(
            tariff_data.get(field, [])
        )

        if actual_count != expected_count:

            raise ValueError(
                f"Unexpected {field} count: {actual_count}"
            )

    # Verify document source metadata
    for field in [
        "source_url",
        "candidate_source_url",
        "source_verification"
    ]:

        if tariff_data.get(field) != metadata.get(field):

            raise ValueError(
                f"Fly91 source metadata mismatch: {field}"
            )

    # Validate document page information
    if tariff_data["total_pages"] != 2:

        raise ValueError(
            "Unexpected Fly91 page count"
        )

    if tariff_data["included_policy_pages"] != [2]:

        raise ValueError(
            "Unexpected included policy pages"
        )

    if tariff_data["excluded_static_fare_pages"] != [1]:

        raise ValueError(
            "Unexpected excluded static fare pages"
        )

    if tariff_data["mixed_content_pages"] != [2]:

        raise ValueError(
            "Unexpected mixed-content pages"
        )

    # Preserve document metadata
    effective_from = tariff_data["effective_from"]

    document_number = tariff_data["document_number"]

    if effective_from != "2026-12-01":

        raise ValueError(
            "Unexpected Fly91 effective date"
        )

    sections = []

    # Preserve blank values without interpreting them
    def display_value(value):

        if value is None:
            return "Not specified (blank in source)"

        return str(value)

    # Extract airport-specific taxes
    for tax in tariff_data["airport_taxes"]:

        text = (
            f"Fly91 Airport Taxes, Fees and Charges\n"
            f"Station: {tax['station']}\n"
            f"CUTE Charge (PHF): "
            f"{display_value(tax['phf'])}\n"
            f"User Development Fee (UDF): "
            f"{display_value(tax['udf'])}\n"
            f"Aviation Security Fee (ASF): "
            f"{display_value(tax['asf'])}\n"
            f"Passenger Service Fee (PSF): "
            f"{display_value(tax['psf'])}\n"
            f"RCF: "
            f"{display_value(tax['rcf'])}\n"
            f"Airport Arrival Tax (AAT): "
            f"{display_value(tax['aat'])}\n"
            f"Goods and Services Tax (GST): "
            f"{display_value(tax['gst'])}\n"
            f"Currency: {tax['currency']}\n"
            f"Additional tax conditions, including RCS "
            f"and SRCS rules, are provided in the "
            f"tariff policy notes.\n"
            f"Effective from: {effective_from}"
        )

        sections.append(
            create_section(
                page_number=tax["page_number"],
                section_title=tax["section_title"],
                content_type="airport_tax",
                text=text,
                station=tax["station"],
                phf=tax["phf"],
                udf=tax["udf"],
                asf=tax["asf"],
                psf=tax["psf"],
                rcf=tax["rcf"],
                aat=tax["aat"],
                gst=tax["gst"],
                currency=tax["currency"],
                effective_from=effective_from,
                document_number=document_number
            )
        )

    # Extract ancillary service charges
    for charge in tariff_data["ancillary_charges"]:

        text = (
            f"Fly91 Ancillary Charges\n"
            f"Service: {charge['service']}\n"
            f"Published amount: "
            f"{display_value(charge['amount'])}\n"
            f"Currency: {charge['currency']}\n"
            f"Effective from: {effective_from}"
        )

        sections.append(
            create_section(
                page_number=charge["page_number"],
                section_title=charge["section_title"],
                content_type="ancillary_charge",
                text=text,
                service=charge["service"],
                amount=charge["amount"],
                currency=charge["currency"],
                effective_from=effective_from,
                document_number=document_number
            )
        )

    # Extract numbered policy notes
    for note in tariff_data["policy_notes"]:

        text = (
            f"Fly91 Tariff Policy Note "
            f"{note['note_number']}\n"
            f"{note['section_title']}\n"
            f"{note['text']}\n"
            f"Effective from: {effective_from}"
        )

        sections.append(
            create_section(
                page_number=note["page_number"],
                section_title=note["section_title"],
                content_type="policy_note",
                text=text,
                note_number=note["note_number"],
                effective_from=effective_from,
                document_number=document_number
            )
        )

    # Validate final policy section distribution
    from collections import Counter

    section_counts = Counter(
        section["content_type"]
        for section in sections
    )

    expected_distribution = {
        "airport_tax": 13,
        "ancillary_charge": 8,
        "policy_note": 11
    }

    if len(sections) != 32:

        raise ValueError(
            "Unexpected Fly91 policy section count"
        )

    if dict(section_counts) != expected_distribution:

        raise ValueError(
            "Unexpected Fly91 section distribution"
        )

    # Validate policy page numbers
    if any(
        section["page_number"] != 2
        for section in sections
    ):

        raise ValueError(
            "Unexpected Fly91 policy page"
        )

    # Prevent static fares from entering policy sections
    if any(
        section["content_type"] == "static_fare"
        for section in sections
    ):

        raise ValueError(
            "Static fare found in policy sections"
        )

    # Keep unverified policies disabled for retrieval
    if any(
        section["retrieval_eligible"] is not False
        or section["verification_status"] != "PENDING"
        for section in sections
    ):

        raise ValueError(
            "Unverified Fly91 policy enabled for retrieval"
        )

    return {
        "title": Path(metadata["file_path"]).stem,

        "source_url": tariff_data.get("source_url"),

        "total_pages": tariff_data["total_pages"],

        "sections": sections,

        "extraction_method": "fly91_structured_tariff",

        "structured_data_path": str(
            structured_path.relative_to(DATA_DIR)
        ),

        "document_number": document_number,

        "effective_from": effective_from,

        "document_updated_date": tariff_data.get(
            "document_updated_date"
        ),

        "excluded_fare_records": len(
            tariff_data["static_fares"]
        ),

        "excluded_fare_pages": [1],

        "included_policy_pages": [2],

        "mixed_content_pages": [2],

        "static_fare_source_pages": [1, 2],

        "static_fares_extracted": True,

        "static_fares_included_in_rag": False,

        "static_fares_preserved_in_original_pdf": True,

        "static_fares_preserved_in_structured_json": True,

        "structural_validation_status": "PASS"
    }


# Extract Air India Express structured fees and policies
def extract_air_india_express_structured_fees(metadata):

    from collections import Counter

    from backend.app.rag.air_india_express_fees_extractor import (
        validate_fees_data
    )

    # Load verified structured JSON
    fees_data, structured_path = (
        load_structured_tariff(metadata)
    )

    # Verify saved structural validation
    checks = fees_data.get(
        "validation_checks",
        {}
    )

    if len(checks) != 53 or not all(
        value is True
        for value in checks.values()
    ):

        raise ValueError(
            "Air India Express structural validation failed"
        )

    # Revalidate saved structured records
    current_checks = validate_fees_data(
        fees_data
    )

    if current_checks != checks or not all(
        value is True
        for value in current_checks.values()
    ):

        raise ValueError(
            "Air India Express record revalidation failed"
        )

    # Verify document source metadata
    for field in [
        "source_url",
        "candidate_source_url",
        "source_verification"
    ]:

        if fees_data.get(field) != metadata.get(field):

            raise ValueError(
                f"Air India Express source metadata mismatch: {field}"
            )

    # Verify expected document structure
    if fees_data["total_pages"] != 3:

        raise ValueError(
            "Unexpected Air India Express page count"
        )

    if fees_data["included_policy_pages"] != [1, 2, 3]:

        raise ValueError(
            "Unexpected included policy pages"
        )

    if len(fees_data["raw_tables"]) != 27:

        raise ValueError(
            "Unexpected Air India Express table count"
        )

    if len(fees_data["records"]) != 211:

        raise ValueError(
            "Unexpected Air India Express record count"
        )

    if len(fees_data["policy_notes"]) != 3:

        raise ValueError(
            "Unexpected additional policy text count"
        )

    # Preserve blank and missing values
    def display_value(value):

        if value is None:

            return "Not specified or merged in source"

        if isinstance(value, str) and not value.strip():

            return "Blank in source"

        return str(value)

    sections = []

    # Convert structured table records into policy sections
    for record in fees_data["records"]:

        page_number = record["page_number"]

        table_index = record["table_index"]

        row_number = record["row_number"]

        section_title = record["section_title"]

        record_type = record["record_type"]

        travel_scope = record["travel_scope"]

        currency = record.get("currency")

        currency_amounts = record.get(
            "currency_amounts",
            {}
        )

        policy_condition = record.get(
            "policy_condition"
        )

        # Preserve existing record conditions
        conditions = [
            str(condition)
            for condition in record.get("conditions", [])
            if condition
        ]

        # Preserve domestic general fee applicability
        if page_number == 1 and travel_scope == "domestic":

            conditions.append(
                "All fees displayed are per passenger per journey "
                "(unless specified) for one-way direct flights, "
                "including taxes if applicable."
            )

            conditions.append(
                "Prices may vary depending on the travel period, "
                "but will not be higher than those reflected "
                "in the published table."
            )

        # Preserve domestic baggage conditions
        if (
            page_number == 1
            and record_type == "baggage_fee"
            and travel_scope == "domestic"
        ):

            conditions.append(
                "Domestic free checked baggage: one piece up to "
                "15 kg, or two pieces up to 25 kg in business "
                "class. Lite fares have nil piece and allowance."
            )

            conditions.append(
                "The carrier will not accept an individual item "
                "exceeding 32 kg or the published dimensions "
                "of 81 cm height, 119 cm width and 119 cm depth."
            )

        # Preserve domestic booking modification cutoff
        if (
            page_number == 1
            and record_type == "fare_policy"
            and travel_scope == "domestic"
        ):

            conditions.append(
                "Any modification to the booking can be done "
                "2 hours prior to scheduled departure."
            )

        # Preserve pre-book meal availability condition
        if page_number == 1 and table_index == 0:

            conditions.append(
                "For flight duration less than 75 minutes, "
                "only Lite bites will be available "
                "instead of Hot Meals."
            )

        # Preserve airport bundle booking condition
        if page_number == 1 and table_index == 1:

            conditions.append(
                "Airport bundles can be requested at the airport "
                "within 12 hours of scheduled departure."
            )

        # Preserve international connecting baggage condition
        if page_number == 1 and table_index == 4:

            conditions.append(
                "ICB fees are subject to verification of "
                "the boarding pass of the international "
                "connecting flight."
            )

        # Preserve seat price currency conditions
        if (
            (page_number == 1 and table_index == 9)
            or (page_number == 2 and table_index == 4)
        ):

            conditions.append(
                "Published seat prices apply when paying in INR. "
                "Prices in other currencies may vary depending "
                "on currency exchange and other charges."
            )

        # Preserve international pre-book baggage currency conditions
        if page_number == 2 and table_index in (2, 3):

            conditions.append(
                "For other currencies, prices may vary depending "
                "on currency exchange and other charges."
            )

        # Preserve international service fee currency notation
        if page_number == 2 and table_index == 5:

            if any(
                "$$" in str(value)
                for value in record["fields"].values()
            ):

                conditions.append(
                    "$$ means as per currency exchange rate."
                )

        # Preserve international change fee exchange conditions
        if page_number == 2 and table_index == 6:

            conditions.extend(
                fees_data["currency_exchange_notes"]
            )

        # Remove repeated conditions
        conditions = list(
            dict.fromkeys(conditions)
        )

        # Build standalone policy text
        lines = [
            "Air India Express Fees and Charges",
            f"Section: {section_title}",
            f"Travel scope: {travel_scope.replace('_', ' ')}",
            f"Record type: {record_type.replace('_', ' ')}",
            f"Source page: {page_number}"
        ]

        # Preserve normalized table fields
        for field, value in record["fields"].items():

            lines.append(
                f"{field}: {display_value(value)}"
            )

        # Preserve published currency
        if currency:

            lines.append(
                f"Currency: {currency}"
            )

        # Preserve individual currency amounts
        if currency_amounts:

            lines.append(
                "Published currency-specific values:"
            )

            for code, amount in currency_amounts.items():

                lines.append(
                    f"{code}: {display_value(amount)}"
                )

        # Preserve non-numeric policy conditions
        if policy_condition:

            lines.append(
                f"Policy condition: {policy_condition}"
            )

        # Preserve merged currency conversion text
        if record.get("currency_conversion"):

            lines.append(
                "Currency conversion: "
                + record["currency_conversion"]
            )

        # Preserve original combined currency text
        if record.get("original_currency_text"):

            lines.append(
                "Original currency text: "
                + record["original_currency_text"]
            )

        # Include associated policy conditions
        if conditions:

            lines.append(
                "Applicable conditions and exceptions:"
            )

            for condition in conditions:

                lines.append(condition)

        # Preserve policy section metadata
        sections.append(
            create_section(
                page_number=page_number,
                section_title=section_title,
                content_type=record_type,
                text="\n".join(lines),
                table_index=table_index,
                row_number=row_number,
                travel_scope=travel_scope,
                currency=currency,
                currency_amounts=currency_amounts,
                policy_condition=policy_condition,
                conditions=conditions,
                requires_semantic_review=True
            )
        )

    # Preserve additional non-table policy text
    for note in fees_data["policy_notes"]:

        page_number = note["page_number"]

        text = (
            "Air India Express Additional Policy Text\n"
            f"Source page: {page_number}\n"
            f"{note['raw_text']}"
        )

        sections.append(
            create_section(
                page_number=page_number,
                section_title=note["section_title"],
                content_type="policy_note",
                text=text,
                travel_scope=(
                    "domestic"
                    if page_number == 1
                    else "international"
                ),
                requires_semantic_review=True
            )
        )

    # Validate final section distribution
    expected_distribution = {
        "addon_pack": 18,
        "baggage_fee": 79,
        "fare_policy": 63,
        "handling_fee": 3,
        "policy_note": 4,
        "seat_fee": 8,
        "service_fee": 39
    }

    section_distribution = Counter(
        section["content_type"]
        for section in sections
    )

    if len(sections) != 214:

        raise ValueError(
            "Unexpected Air India Express section count"
        )

    if dict(section_distribution) != expected_distribution:

        raise ValueError(
            "Unexpected Air India Express section distribution"
        )

    # Validate page-wise section counts
    page_distribution = Counter(
        section["page_number"]
        for section in sections
    )

    if dict(page_distribution) != {
        1: 57,
        2: 108,
        3: 49
    }:

        raise ValueError(
            "Unexpected Air India Express page distribution"
        )

    # Verify section character counts
    if any(
        not section["text"].strip()
        or section["character_count"] != len(section["text"])
        for section in sections
    ):

        raise ValueError(
            "Invalid Air India Express policy section text"
        )

    # Keep unverified policies disabled for retrieval
    if any(
        section["verification_status"] != "PENDING"
        or section["retrieval_eligible"] is not False
        for section in sections
    ):

        raise ValueError(
            "Unverified Air India Express policy enabled for retrieval"
        )

    return {
        "title": Path(metadata["file_path"]).stem,

        "source_url": fees_data.get("source_url"),

        "total_pages": fees_data["total_pages"],

        "sections": sections,

        "extraction_method": "air_india_express_structured_fees",

        "structured_data_path": str(
            structured_path.relative_to(DATA_DIR)
        ),

        "included_policy_pages": [1, 2, 3],

        "excluded_fare_pages": [],

        "excluded_fare_records": 0,

        "structured_table_count": 27,

        "structured_record_count": 211,

        "additional_policy_text_count": 3,

        "currency_exchange_notes": fees_data[
            "currency_exchange_notes"
        ],

        "requires_semantic_review": True,

        "structural_validation_status": "PASS"
    }



# Identify Alliance Air structured policy documents
def is_alliance_air_policy(metadata):

    return (
        metadata.get("airline") == "Alliance_Air"
        and metadata.get("filename") in {
            "Alliance_FAQ.pdf",
            "Alliance_Baggage.pdf",
            "Alliance_Air_Restricted_Baggage.pdf"
        }
    )


# Extract saved Alliance Air structured policies
def extract_alliance_air_structured_policy(metadata):

    from backend.app.rag.alliance_air_policy_extractor import (
        validate_policy_data
    )

    structured_path = (
        DATA_DIR
        / "structured_policies"
        / "Alliance_Air"
        / (metadata["document_id"] + ".json")
    )

    if not structured_path.is_file():
        raise FileNotFoundError(structured_path)

    data = json.loads(
        structured_path.read_text(encoding="utf-8")
    )

    # Verify document identity and source metadata
    for field in [
        "document_id",
        "filename",
        "airline",
        "category",
        "file_hash",
        "source_url",
        "candidate_source_url",
        "source_verification"
    ]:

        if data.get(field) != metadata.get(field):
            raise ValueError(
                f"Structured policy metadata mismatch: {field}"
            )

    # Verify original PDF integrity
    if (
        calculate_file_hash(metadata["file_path"])
        != metadata["file_hash"]
    ):
        raise ValueError("Original PDF hash mismatch")

    # Verify saved structural validation
    if data.get("structural_validation_status") != "PASS":
        raise ValueError("Structural validation not passed")

    checks = validate_policy_data(data)

    if (
        not all(checks.values())
        or checks != data.get("validation_checks")
    ):
        raise ValueError("Structured policy validation failed")

    sections = []

    # Preserve original page text
    for page in data["raw_pages"]:

        page_number = page["page_number"]
        text = page["text"].strip()

        if not text:
            raise ValueError(
                f"Empty original page: {page_number}"
            )

        section = create_section(
            page_number=page_number,
            section_title=f"Original Page {page_number}",
            content_type="original_page_text",
            text=text,
            extraction_origin="pdfplumber",
            requires_semantic_review=True,
            contains_unresolved_table_text=any(
                table["page_number"] == page_number
                for table in data["raw_tables"]
            )
        )

        sections.append(section)

    # Convert structured records into readable policy sections
    for record in data["records"]:

        lines = [
            "Airline: Alliance Air",
            f"Document: {data['filename']}",
            f"Section: {record['section_title']}",
            f"Source page: {record['page_number']}",
            f"Record type: {record['record_type']}"
        ]

        # Preserve structured field values
        for field, value in record["fields"].items():

            label = field.replace("_", " ").capitalize()

            if value is None:
                value = "Not confirmed in source"

            elif isinstance(value, (dict, list)):
                value = json.dumps(
                    value,
                    ensure_ascii=False
                )

            lines.append(f"{label}: {value}")

        # Preserve applicable conditions
        if record["conditions"]:

            lines.append("Applicable conditions:")

            for condition in record["conditions"]:
                lines.append(f"- {condition}")

        # Preserve unresolved policy conflicts
        if record["conflicts"]:

            lines.append("Unresolved policy conflicts:")

            for conflict in record["conflicts"]:
                lines.append(f"- {conflict}")

        section = create_section(
            page_number=record["page_number"],
            section_title=record["section_title"],
            content_type=record["record_type"],
            text="\n".join(lines),
            record_id=record["record_id"],
            table_index=record["table_index"],
            extraction_origin=record["extraction_origin"],
            structured_fields=record["fields"],
            conditions=record["conditions"],
            conflicts=record["conflicts"],
            requires_semantic_review=True
        )

        sections.append(section)

    # Verify expected section count
    expected_sections = (
        data["total_pages"] + data["total_records"]
    )

    if len(sections) != expected_sections:
        raise ValueError("Unexpected policy section count")

    # Verify pending policy review status
    if any(
        section["verification_status"] != "PENDING"
        or section["retrieval_eligible"] is not False
        for section in sections
    ):
        raise ValueError("Unexpected policy review status")

    return {
        "title": Path(metadata["filename"]).stem,
        "source_url": data.get("source_url"),
        "total_pages": data["total_pages"],
        "sections": sections,
        "extraction_method": "alliance_air_structured_policy",
        "structured_data_path": str(
            structured_path.relative_to(DATA_DIR)
        ),
        "included_policy_pages": list(
            range(1, data["total_pages"] + 1)
        ),
        "excluded_fare_pages": [],
        "excluded_fare_records": 0,
        "structured_table_count": data["total_tables"],
        "structured_record_count": data["total_records"],
        "requires_semantic_review": True,
        "structural_validation_status": "PASS"
    }


# Extract normal PDF documents
def extract_pdf(file_path):

    reader = PdfReader(file_path)

    sections = []

    for page_number, page in enumerate(
        reader.pages,
        start=1
    ):

        text = page.extract_text() or ""

        text = normalize_text(text)

        sections.append({
            "page_number": page_number,
            "text": text,
            "character_count": len(text)
        })

    return {
        "title": file_path.stem,
        "source_url": None,
        "total_pages": len(reader.pages),
        "sections": sections,
        "extraction_method": "pypdf"
    }


# Extract HTML documents
def extract_html(file_path):

    html = file_path.read_text(
        encoding="utf-8",
        errors="replace"
    )

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    # Extract document title
    title = (
        soup.title.get_text(" ", strip=True)
        if soup.title
        else file_path.stem
    )

    # Extract canonical source URL
    canonical = soup.find(
        "link",
        rel="canonical"
    )

    source_url = (
        canonical.get("href")
        if canonical
        else None
    )

    # Remove unnecessary HTML elements
    for tag in soup.find_all([
        "script",
        "style",
        "noscript",
        "iframe",
        "svg",
        "nav"
    ]):

        tag.decompose()

    # Preserve table content
    for table in soup.find_all("table"):

        rows = []

        for row in table.find_all("tr"):

            cells = [
                normalize_text(
                    cell.get_text(
                        " ",
                        strip=True
                    )
                )
                for cell in row.find_all([
                    "th",
                    "td"
                ])
            ]

            if cells:

                rows.append(
                    " | ".join(cells)
                )

        table_text = "\n".join(rows)

        replacement = soup.new_tag("pre")

        replacement.string = (
            "\n[TABLE]\n"
            + table_text
            + "\n[/TABLE]\n"
        )

        table.replace_with(replacement)

    # Extract remaining page content
    content = (
        soup.body
        if soup.body
        else soup
    )

    text = normalize_text(
        content.get_text(
            separator="\n",
            strip=True
        )
    )

    return {
        "title": title,
        "source_url": source_url,
        "total_pages": None,
        "sections": [
            {
                "page_number": None,
                "text": text,
                "character_count": len(text)
            }
        ],
        "extraction_method": "beautifulsoup"
    }


# Extract plain text documents
def extract_txt(file_path):

    text = normalize_text(
        file_path.read_text(
            encoding="utf-8",
            errors="replace"
        )
    )

    return {
        "title": file_path.stem,
        "source_url": None,
        "total_pages": None,
        "sections": [
            {
                "page_number": None,
                "text": text,
                "character_count": len(text)
            }
        ],
        "extraction_method": "plain_text"
    }


# Select suitable extraction method
def extract_document(file_path, metadata=None):

    file_path = Path(file_path)

    extension = file_path.suffix.lower()

    if not file_path.is_file():

        raise FileNotFoundError(file_path)

    # Select IndiGo structured tariff extraction
    if metadata and is_structured_tariff(metadata):

        return extract_structured_tariff(
            metadata
        )

    # Select Air India structured tariff extraction
    if metadata and is_air_india_tariff(metadata):

        return extract_air_india_structured_tariff(
            metadata
        )

    # Select Alliance Air structured tariff extraction
    if metadata and is_alliance_air_tariff(metadata):

        return extract_alliance_air_structured_tariff(
            metadata
        )

    # Select Fly91 structured tariff extraction
    if metadata and is_fly91_tariff(metadata):

        return extract_fly91_structured_tariff(
            metadata
        )

    # Select Air India Express structured fees extraction
    if metadata and is_air_india_express_fees(metadata):

        return extract_air_india_express_structured_fees(
            metadata
        )

    # Select Alliance Air structured policy extraction
    if metadata and is_alliance_air_policy(metadata):
        return extract_alliance_air_structured_policy(metadata)

    # Select normal PDF extraction
    if extension == ".pdf":

        return extract_pdf(file_path)

    # Select HTML extraction
    elif extension in [".html", ".htm"]:

        return extract_html(file_path)

    # Select plain text extraction
    elif extension == ".txt":

        return extract_txt(file_path)

    else:

        raise ValueError(
            f"Unsupported file format: {extension}"
        )


# Preserve document source metadata
def get_source_metadata(metadata, extracted):

    source_url = metadata.get(
        "source_url"
    )

    candidate_source_url = metadata.get(
        "candidate_source_url"
    )

    source_verification = metadata.get(
        "source_verification"
    )

    # Use extracted URL when no recorded URL exists
    if not source_url and not candidate_source_url:

        source_url = extracted.get(
            "source_url"
        )

        if source_url:

            source_verification = (
                "EXTRACTED_URL_UNVERIFIED"
            )

    # Preserve source verification status
    if not source_verification:

        if source_url:

            source_verification = (
                "RECORDED_SOURCE_UNVERIFIED"
            )

        elif candidate_source_url:

            source_verification = (
                "CANDIDATE_UNVERIFIED"
            )

        else:

            source_verification = "MISSING"

    return {
        "source_url": source_url,
        "candidate_source_url": candidate_source_url,
        "source_verification": source_verification
    }


# Extract all uploaded documents
def extract_all_documents(
    target_filename=None,
    dry_run=True
):

    successful = 0

    structured_documents = 0

    excluded_fare_records = 0

    uncounted_fare_documents = 0

    empty_documents = []

    short_documents = []

    missing_source_urls = []

    candidate_source_urls = []

    empty_pdf_pages = []

    errors = []

    processed_documents = 0

    # Load metadata files
    metadata_files = sorted(
        METADATA_DIR.glob("*.json")
    )

    # Define supported structured extraction methods
    structured_methods = {
        "structured_tariff",
        "air_india_structured_tariff",
        "alliance_air_structured_tariff",
        "fly91_structured_tariff",
        "air_india_express_structured_fees",
        "alliance_air_structured_policy",
    }

    print(
        "Total metadata records:",
        len(metadata_files)
    )

    print(
        "Target filename:",
        target_filename or "ALL"
    )

    print("Dry run:", dry_run)

    print("\nStarting text extraction...\n")

    # Process each document
    for metadata_file in metadata_files:

        try:

            metadata = json.loads(
                metadata_file.read_text(
                    encoding="utf-8"
                )
            )

            # Process only selected document when requested
            if (
                target_filename
                and metadata["filename"] != target_filename
            ):

                continue

            processed_documents += 1

            document_id = metadata["document_id"]

            file_path = Path(
                metadata["file_path"]
            )

            # Extract document content
            extracted = extract_document(
                file_path,
                metadata
            )

            sections = extracted["sections"]

            total_characters = sum(
                section["character_count"]
                for section in sections
            )

            extraction_method = extracted[
                "extraction_method"
            ]

            # Identify empty PDF sections
            if file_path.suffix.lower() == ".pdf":

                for section in sections:

                    if section["character_count"] == 0:

                        empty_pdf_pages.append({
                            "filename": metadata["filename"],
                            "page_number": section["page_number"]
                        })

            # Preserve source metadata
            source_metadata = get_source_metadata(
                metadata,
                extracted
            )

            if source_metadata["candidate_source_url"]:

                candidate_source_urls.append(
                    metadata["filename"]
                )

            if (
                not source_metadata["source_url"]
                and not source_metadata["candidate_source_url"]
            ):

                missing_source_urls.append(
                    metadata["filename"]
                )

            # Identify empty and short documents
            if total_characters == 0:

                empty_documents.append(
                    metadata["filename"]
                )

                status = "EMPTY"

            else:
                

                status = "EXTRACTED"

                if total_characters < 500:

                    short_documents.append({
                        "filename": metadata["filename"],
                        "characters": total_characters
                    })

            # Create extracted document record
            output = {
                "document_id": document_id,

                "filename": metadata["filename"],

                "airline": metadata["airline"],

                "category": metadata["category"],

                "file_type": metadata["file_type"],

                "file_path": str(file_path),

                "file_hash": metadata.get("file_hash"),

                "title": extracted["title"],

                **source_metadata,

                "total_pages": extracted["total_pages"],

                "total_characters": total_characters,

                "sections": sections,

                "extraction_method": extraction_method,

                "processing_status": status,

                "verification_status": "PENDING",

                "retrieval_eligible": False
            }

            # Preserve structured tariff metadata
            if extraction_method in structured_methods:

                structured_fields = [
                    "structured_data_path",
                    "excluded_fare_records",
                    "excluded_fare_pages",
                    "included_policy_pages",
                    "structural_validation_status",
                    "document_updated_date",
                    "document_index_text",
                    "static_fares_extracted",
                    "static_fares_preserved_in_original_pdf",
                    "excluded_promotional_fare_records",
                    "excluded_historical_policy_records",
                    "historical_records_preserved_in_structured_json",
                    "document_number",
                    "effective_from",
                    "mixed_content_pages",
                    "static_fare_source_pages",
                    "static_fares_included_in_rag",
                    "static_fares_preserved_in_structured_json",
                    "structured_table_count",
                    "structured_record_count",
                    "additional_policy_text_count",
                    "currency_exchange_notes",
                    "requires_semantic_review"
                ]

                for field in structured_fields:

                    if field in extracted:

                        output[field] = extracted[field]

            # Define extracted JSON location
            output_folder = (
                EXTRACTED_DIR
                / metadata["airline"]
                / metadata["category"]
            )

            output_path = (
                output_folder
                / f"{document_id}.json"
            )

            # Save only when dry run is disabled
            if not dry_run:

                save_json(
                    output_path,
                    output
                )

            # Update successful extraction count
            if status == "EXTRACTED":

                successful += 1

            # Count structured tariff documents
            if extraction_method in structured_methods:

                structured_documents += 1

                fare_count = extracted.get(
                    "excluded_fare_records"
                )

                if fare_count is None:

                    uncounted_fare_documents += 1

                else:

                    excluded_fare_records += fare_count

            # Display document extraction status
            print(
                f"{status}: {metadata['filename']} | "
                f"Characters: {total_characters} | "
                f"Method: {extraction_method}"
            )

            # Display structured tariff details
            if extraction_method in structured_methods:

                print(
                    "Policy sections:",
                    len(sections)
                )

                print(
                    "Included policy pages:",
                    extracted["included_policy_pages"]
                )

                print(
                    "Excluded fare pages:",
                    extracted["excluded_fare_pages"]
                )

                fare_count = extracted.get(
                    "excluded_fare_records"
                )

                print(
                    "Excluded static fare records:",
                    fare_count
                    if fare_count is not None
                    else "Not counted"
                )

                if "mixed_content_pages" in extracted:

                    print(
                        "Mixed-content pages:",
                        extracted["mixed_content_pages"]
                    )

                if "static_fare_source_pages" in extracted:

                    print(
                        "Static fare source pages:",
                        extracted["static_fare_source_pages"]
                    )

                if "excluded_promotional_fare_records" in extracted:

                    print(
                        "Excluded promotional fares:",
                        extracted["excluded_promotional_fare_records"]
                    )

                if "excluded_historical_policy_records" in extracted:

                    print(
                        "Excluded historical policies:",
                        extracted["excluded_historical_policy_records"]
                    )

                print(
                    "Structured validation:",
                    extracted["structural_validation_status"]
                )

                print(
                    "Retrieval eligible:",
                    output["retrieval_eligible"]
                )

            print(
                "Output path:",
                output_path
            )

        # Preserve extraction errors
        except Exception as error:

            errors.append({
                "metadata_file": metadata_file.name,
                "error": str(error)
            })

            print(
                f"ERROR: {metadata_file.name} | {error}"
            )

    # Check whether requested document exists
    if target_filename and processed_documents == 0:

        errors.append({
            "filename": target_filename,
            "error": "Target document not found"
        })

    # Display extraction summary
    print("\n--- TEXT EXTRACTION SUMMARY ---")

    print("Dry run:", dry_run)

    print(
        "Total documents:",
        len(metadata_files)
    )

    print(
        "Processed documents:",
        processed_documents
    )

    print(
        "Successfully extracted:",
        successful
    )

    print(
        "Structured tariff documents:",
        structured_documents
    )

    print(
        "Excluded static fare records (known count):",
        excluded_fare_records
    )

    print(
        "Documents with uncounted static fares:",
        uncounted_fare_documents
    )

    print(
        "Empty documents:",
        len(empty_documents)
    )

    print(
        "Short documents:",
        len(short_documents)
    )

    print(
        "Candidate source URLs:",
        len(candidate_source_urls)
    )

    print(
        "Missing source URLs:",
        len(missing_source_urls)
    )

    print(
        "Empty PDF sections:",
        len(empty_pdf_pages)
    )

    print(
        "Errors:",
        len(errors)
    )

    # Display empty documents
    print("\n--- EMPTY DOCUMENTS ---")

    for document in empty_documents:

        print(document)

    # Display short documents
    print("\n--- SHORT DOCUMENTS ---")

    for document in short_documents:

        print(document)

    # Display candidate source URLs
    print("\n--- CANDIDATE SOURCE URLS ---")

    for document in candidate_source_urls:

        print(document)

    # Display missing source URLs
    print("\n--- MISSING SOURCE URLS ---")

    for document in missing_source_urls:

        print(document)

    # Display empty PDF sections
    print("\n--- EMPTY PDF SECTIONS ---")

    for page in empty_pdf_pages:

        print(page)

    # Display extraction errors
    print("\n--- ERROR DETAILS ---")

    for error in errors:

        print(error)

    # Display completion status
    if dry_run:

        print("\nDry run completed.")

        print(
            "No extracted JSON files were modified."
        )

    else:

        print("\nExtraction completed.")

    return {
        "processed_documents": processed_documents,

        "successful": successful,

        "structured_documents": structured_documents,

        "excluded_fare_records": excluded_fare_records,

        "uncounted_fare_documents": uncounted_fare_documents,

        "errors": errors
    }


# Run extraction in dry-run mode by default
if __name__ == "__main__":

    extract_all_documents(
        dry_run=True
    )
