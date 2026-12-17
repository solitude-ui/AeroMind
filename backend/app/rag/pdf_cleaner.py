import re
import unicodedata
from collections import Counter


# Normalize text for safe comparison
def normalize_comparison_text(text):

    text = unicodedata.normalize("NFKC", text)

    return " ".join(text.split()).casefold()


# Define previously reviewed footer content
ALLIANCE_FOOTER_LINES = {
    "DGCA",
    "Disclaimers",
    "Feedback",
    "Flight Status",
    "MoCA",
    "Passenger Charter",
    "Privacy Policy",
    "RTI",
    "Tenders",
    "Terms and Conditions",
    "Copyright \u00a9 2021 Alliance Air. All rights reserved."
}


# Define complete reviewed page 3 content
ALLIANCE_FULL_FOOTER = """
Let's Stay Connected
DGCA
Disclaimers
Feedback
Flight Status
MoCA
Passenger Charter
Privacy Policy
RTI
Tenders
Terms and Conditions
Copyright \u00a9 2021 Alliance Air. All rights reserved.
Awards
Press Releases
Quick Links
Flight Schedule
Tariff Sheet
Restricted Baggage
Baggage Information
FAQs
Forms and Downloads
GST Invoice
Refunds
Travel Help
New Initiative
Travel Guide
Terms and Conditions
Right To Information
Passenger Charter
Disclaimer
Conditions of Carriage
Services
Cargo Services
Advertise with Us
Group Booking
Charter
Contact Us
Airports
Tenders
Careers
Corporate Office
12/10/26, 10:58 PM Alliance Air
https://www.allianceair.in/travel 3/3
"""


# Define important policy headings
ALLIANCE_PROTECTED_HEADINGS = [
    "Contact details to be provided in the booking",
    "Web Check-in",
    "Kiosk Check-in",
    "City Check-in",
    "On-Board Facilities",
    "Entry Permit for entering in Lakshadweep"
]


# Normalize individual non-empty lines
def normalize_lines(text):

    return [
        normalize_comparison_text(line)
        for line in text.splitlines()
        if line.strip()
    ]


# Clean the reviewed Alliance Air travel guide
def clean_alliance_travel_guide(text, page_number):

    stats = Counter()

    original_text = text

    stats["alliance_pages_checked"] += 1

    # Remove reviewed navigation from page 2
    if page_number == 2:

        marker = re.search(
            r"(?m)^Top Destinations[ \t]*$",
            text
        )

        if marker:

            candidate = text[
                :marker.start()
            ].strip()

            removed_text = text[
                marker.start():
            ]

            # Confirm expected navigation content
            navigation_confirmed = all(
                label in removed_text
                for label in [
                    "Our Routes",
                    "Board of Directors",
                    "Financials",
                    "Media Kit"
                ]
            )

            # Confirm important policy headings remain
            policies_preserved = all(
                heading in candidate
                for heading in ALLIANCE_PROTECTED_HEADINGS
            )

            if navigation_confirmed and policies_preserved:

                text = candidate

                stats["alliance_pages_cleaned"] += 1

            else:

                stats["alliance_manual_review_required"] += 1

    # Exclude reviewed footer-only page 3
    elif page_number == 3:

        actual_lines = normalize_lines(text)

        expected_full_lines = normalize_lines(
            ALLIANCE_FULL_FOOTER
        )

        expected_short_lines = {
            normalize_comparison_text(line)
            for line in ALLIANCE_FOOTER_LINES
        }

        # Verify complete extracted footer
        full_footer_match = (
            actual_lines == expected_full_lines
        )

        # Verify previously preprocessed footer
        short_footer_match = (
            len(actual_lines) == len(expected_short_lines)
            and set(actual_lines) == expected_short_lines
        )

        # Exclude only reviewed footer content
        if full_footer_match or short_footer_match:

            text = ""

            stats["alliance_footer_pages_excluded"] += 1

        elif actual_lines:

            stats["alliance_manual_review_required"] += 1

    # Calculate removed characters
    stats["characters_removed"] += (
        len(original_text) - len(text)
    )

    return text, stats


# Apply document-specific PDF cleaning rules
def clean_airline_pdf(
    text,
    airline,
    filename,
    page_number
):

    stats = Counter()

    # Apply cleaning only to the reviewed document
    if (
        airline == "Alliance_Air"
        and filename == "Alliance_Air_Checkin_Travel_Guide.pdf"
    ):

        text, cleaning_stats = clean_alliance_travel_guide(
            text,
            page_number
        )

        stats.update(cleaning_stats)

    return text, dict(stats)