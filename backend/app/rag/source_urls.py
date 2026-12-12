
import json

from backend.app.rag.config import (
    METADATA_DIR,
    EXTRACTED_DIR
)


# URLs recovered from original download information
RECOVERED_URLS = {

    "Air_India_Conditions_of_Carriage.pdf":
        "https://www.airindia.com/content/dam/air-india/pdfs/air-india-coc.pdf",

    "Air_India_Tariff_Sheet_2026.pdf":
        "https://www.airindia.com/content/dam/air-india/pdfs/tariff/TARIFF-SHEET-AS-ON-01Dec26.pdf",

    "Alliance_Air_Restricted_Baggage.pdf":
        "https://plone.allianceair.in/allianceair/en/assets/restricted-baggage-policies/restricted-baggage-17-01-2025.pdf",

    "Alliance_Air_Domestic_Tariff_Sheet_2026.pdf":
        "https://plone.allianceair.in/allianceair/en/assets/tariff-sheet/alliance-air-domestic-tariff-sheet-02apr26.pdf/%40%40download/file/Alliance%20Air%20Domestic%20Tariff%20Sheet-02APR26.pdf",

    "Conditions of Carriage.pdf":
        "https://plone.allianceair.in/allianceair/en/assets/conditions-of-carriage.pdf/%40%40download/file/Conditions%20of%20Carriage.pdf",

    "Fly91_Tariff_Sheet.pdf":
        "https://fly91.in/resources/tariff-sheet.pdf",

    "IndiGo_Tariff_Sheet_2026.pdf":
        "https://www.goindigo.in/content/dam/s6web/in/en/assets/documents/tariff_sheet/IndiGo_Tariff_Sheet_2026-07-01.pdf",

    "SpiceJet_Fees_and_Charges.html":
        "https://classic.spicejet.com/FeesCharges.aspx"
}


# Source references recorded during document collection
RECORDED_URLS = {

    "Air_India_Express_Fees_and_Charges.pdf":
        "https://www.airindiaexpress.com/content/dam/airindiaexpress/documents/mandatory-disclosure/fees-and-charges.pdf",

    "Alliance_Baggage.pdf":
        "https://plone.allianceair.in/allianceair/en/assets/policy/baggage-policy-19-08-2026.pdf",

    "Alliance_Air_Checkin_Travel_Guide.pdf":
        "https://www.allianceair.in/travel",

    "Alliance_FAQ.pdf":
        "https://plone.allianceair.in/allianceair/en/assets/faqs/faqs-25-8-2025.pdf"
}


# SpiceJet candidate source URLs
CANDIDATE_URLS = {

    "SpiceJet_Recovered_Baggage_Domestic.html":
        "https://corporate.spicejet.com/AirTravelBaggageFaq.aspx",

    "SpiceJet_Recovered_Baggage_International.html":
        "https://corporate.spicejet.com/AirTravelBaggageFaq.aspx",

    "SpiceJet_Recovered_Baggage_Interline.html":
        "https://corporate.spicejet.com/Tnc.aspx",

    "SpiceJet_Cancellation_Refund.html":
        "https://corporate.spicejet.com/Tnc.aspx",

    "SpiceJet_Recovered_Cancellation_Refund_Domestic.html":
        "https://corporate.spicejet.com/Tnc.aspx",

    "SpiceJet_Recovered_Cancellation_Refund_International.html":
        "https://corporate.spicejet.com/Tnc.aspx",

    "SpiceJet_Checkin.html":
        "https://corporate.spicejet.com/WebCheckinFaq.aspx",

    "SpiceJet_Recovered_Checkin_Domestic.html":
        "https://corporate.spicejet.com/WebCheckinFaq.aspx",

    "SpiceJet_Recovered_Checkin_International.html":
        "https://corporate.spicejet.com/WebCheckinFaq.aspx",

    "SpiceJet_FAQ.html":
        "https://corporate.spicejet.com/GeneralAirTravelFaq.aspx",

    "SpiceJet_Recovered_Travel_FAQs_Domestic.html":
        "https://corporate.spicejet.com/GeneralAirTravelFaq.aspx",

    "SpiceJet_Recovered_Travel_FAQs_International.html":
        "https://corporate.spicejet.com/GeneralAirTravelFaq.aspx"
}


# Read JSON records
def load_json(file_path):

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


# Save JSON records safely
def save_json(file_path, data):

    temporary_path = file_path.with_suffix(".tmp")

    with open(temporary_path, "w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False
        )

    temporary_path.replace(file_path)


# Determine source information for each document
def get_source_information(data):

    filename = data["filename"]

    if filename in RECOVERED_URLS:

        return {
            "source_url": RECOVERED_URLS[filename],
            "candidate_source_url": None,
            "source_verification": "DOWNLOAD_URL_RECOVERED"
        }

    if filename in RECORDED_URLS:

        return {
            "source_url": RECORDED_URLS[filename],
            "candidate_source_url": None,
            "source_verification": "RECORDED_SOURCE_UNVERIFIED"
        }

    if filename in CANDIDATE_URLS:

        return {
            "source_url": None,
            "candidate_source_url": CANDIDATE_URLS[filename],
            "source_verification": "CANDIDATE_UNVERIFIED"
        }

    if data.get("source_url"):

        return {
            "source_url": data["source_url"],
            "candidate_source_url": None,
            "source_verification": "EXTRACTED_URL_UNVERIFIED"
        }

    return {
        "source_url": None,
        "candidate_source_url": None,
        "source_verification": "MISSING"
    }


# Update extracted and original metadata records
def update_source_urls(dry_run=True):

    extracted_files = sorted(
        EXTRACTED_DIR.rglob("*.json")
    )

    metadata_files = sorted(
        METADATA_DIR.glob("*.json")
    )

    metadata_index = {}

    # Index metadata records using document IDs
    for metadata_file in metadata_files:

        metadata = load_json(metadata_file)

        metadata_index[metadata["document_id"]] = (
            metadata_file,
            metadata
        )

    counts = {
        "DOWNLOAD_URL_RECOVERED": 0,
        "RECORDED_SOURCE_UNVERIFIED": 0,
        "CANDIDATE_UNVERIFIED": 0,
        "EXTRACTED_URL_UNVERIFIED": 0,
        "MISSING": 0
    }

    errors = []
    processed = 0

    print("Dry run:", dry_run)
    print("Extracted records:", len(extracted_files))
    print("Metadata records:", len(metadata_files))

    for extracted_file in extracted_files:

        try:

            # Load extracted document
            extracted = load_json(extracted_file)

            document_id = extracted["document_id"]

            if document_id not in metadata_index:

                raise ValueError(
                    "Matching metadata record not found"
                )

            metadata_file, metadata = metadata_index[document_id]

            # Verify matching document details
            for field in [
                "filename",
                "airline",
                "category",
                "file_hash"
            ]:

                if extracted.get(field) != metadata.get(field):

                    raise ValueError(
                        f"Metadata mismatch: {field}"
                    )

            # Determine source URL and verification status
            source_information = get_source_information(
                extracted
            )

            status = source_information[
                "source_verification"
            ]

            # Preserve source information in both records
            extracted.update(source_information)
            metadata.update(source_information)

            # Keep policy verification pending
            extracted["verification_status"] = "PENDING"
            metadata["verification_status"] = "PENDING"

            # Prevent unverified retrieval
            extracted["retrieval_eligible"] = False
            metadata["retrieval_eligible"] = False

            # Write changes only during actual execution
            if not dry_run:

                save_json(metadata_file, metadata)
                save_json(extracted_file, extracted)

            counts[status] += 1
            processed += 1

            print(
                f"{status}: {extracted['filename']}"
            )

        except Exception as error:

            errors.append({
                "file": extracted_file.name,
                "error": str(error)
            })

            print(
                f"ERROR: {extracted_file.name} | {error}"
            )

    # Display source recovery summary
    print("\n--- SOURCE URL SUMMARY ---")

    print("Dry run:", dry_run)
    print("Processed documents:", processed)

    print(
        "Download URLs recovered:",
        counts["DOWNLOAD_URL_RECOVERED"]
    )

    print(
        "Previously recorded sources:",
        counts["RECORDED_SOURCE_UNVERIFIED"]
    )

    print(
        "Candidate URLs:",
        counts["CANDIDATE_UNVERIFIED"]
    )

    print(
        "Existing extracted URLs:",
        counts["EXTRACTED_URL_UNVERIFIED"]
    )

    print(
        "Missing source references:",
        counts["MISSING"]
    )

    print("Errors:", len(errors))

    print("\n--- ERROR DETAILS ---")

    for error in errors:
        print(error)


# Run source URL validation without modifying files
if __name__ == "__main__":
    update_source_urls(dry_run=True)
