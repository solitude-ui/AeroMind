import hashlib

from bs4 import BeautifulSoup
from collections import Counter
from urllib.parse import urlparse


# Define reviewed Star Air document
STAR_AIR_TARGET_FILENAME = "Star_Air_Fare_Rules_Latest.html"


# Define reviewed recruitment content fingerprint
STAR_AIR_RECRUITMENT_HASH = (
    "d0cbbd729e6b6bcc264327c10173d72b00"
    "ded524a498a4bb9845dadd3b0e5232"
)


# Identify Air India promotional flight links
def is_air_india_promotional_link(link):

    href = link.get("href", "")

    parsed = urlparse(href)

    return (
        "/book-flights/" in parsed.path
        and parsed.hostname in {
            None,
            "www.airindia.com",
            "airindia.com"
        }
    )


# Remove promotional-only Air India containers
def clean_air_india_html(soup):

    stats = Counter()

    containers = soup.select(".aiHyperLinks")

    for container in containers:

        if container.parent is None:
            continue

        stats["containers_checked"] += 1

        links = container.find_all("a")

        promotional_links = [
            link for link in links
            if is_air_india_promotional_link(link)
        ]

        if not promotional_links:
            continue

        copy = BeautifulSoup(
            str(container),
            "html.parser"
        )

        for link in copy.find_all("a"):

            if is_air_india_promotional_link(link):
                link.decompose()

        remaining_text = copy.get_text(
            " ", strip=True
        )

        safe_candidate = (
            len(links) == len(promotional_links)
            and not remaining_text
            and not container.find([
                "table",
                "form",
                "input",
                "button",
                "img",
                "video",
                "audio",
                "iframe",
                "svg"
            ])
        )

        if safe_candidate:

            stats["containers_removed"] += 1

            stats["promotional_links_removed"] += len(
                promotional_links
            )

            container.decompose()

        else:

            stats["containers_preserved"] += 1

    return stats


# Remove unnecessary SpiceJet corporate menu branches
def clean_spicejet_html(soup):

    stats = Counter()

    unwanted_labels = {
        "investors",
        "spice route magazine",
        "corporate overview",
        "careers",
        "media centre"
    }

    protected_labels = {
        "excess baggage",
        "international connection baggage",
        "special assistance",
        "terms of carriage",
        "faq",
        "citizen's charter",
        "know your rights",
        "zero cancellation",
        "zero cancellation - international",
        "contact us",
        "airports",
        "international offices"
    }

    for container in soup.select("#smoothmenu1"):

        stats["navigation_containers_checked"] += 1

        for item in list(container.find_all("li")):

            if item.parent is None:
                continue

            link = item.find(
                "a",
                recursive=False
            )

            if link is None:
                continue

            label = link.get_text(
                " ", strip=True
            ).casefold()

            if label not in unwanted_labels:
                continue

            branch_links = item.find_all("a")

            branch_labels = {
                a.get_text(
                    " ", strip=True
                ).casefold()
                for a in branch_links
            }

            # Preserve important passenger policy links
            if branch_labels & protected_labels:

                stats["branches_preserved"] += 1

                continue

            # Preserve important HTML elements
            if item.find([
                "table",
                "form",
                "input",
                "button",
                "article",
                "iframe",
                "img",
                "video",
                "audio",
                "svg"
            ]):

                stats["branches_preserved"] += 1

                continue

            copy = BeautifulSoup(
                str(item),
                "html.parser"
            )

            for tag in copy.find_all([
                "script",
                "style",
                "noscript"
            ]):

                tag.decompose()

            for a in copy.find_all("a"):

                a.decompose()

            # Preserve branches containing additional text
            if copy.get_text(" ", strip=True):

                stats["branches_preserved"] += 1

                continue

            stats["corporate_branches_removed"] += 1

            stats["corporate_links_removed"] += len(
                branch_links
            )

            item.decompose()

    return stats


# Remove reviewed Akasa Air navigation links
def clean_akasa_air_html(soup):

    stats = Counter()

    unwanted_labels = {
        "why fly akasa",
        "about us",
        "leadership team",
        "our commitment",
        "our fleet",
        "careers",
        "akasa skycadet programme",
        "akasa aircraft maintenance engineering training programme",
        "akasa agents login",
        "sme login",
        "supplier code of conduct",
        "whistle blower policy",
        "newsroom",
        "spotlight",
        "press releases",
        "company statements",
        "digital press kit",
        "advertise with us"
    }

    containers = soup.select(
        "div.hidden.grid-cols-4.grid-rows-1"
    )

    for container in containers:

        stats["akasa_containers_checked"] += 1

        for link in list(container.find_all("a")):

            label = link.get_text(
                " ", strip=True
            ).casefold()

            if label not in unwanted_labels:
                continue

            # Preserve important HTML elements
            if link.find([
                "table",
                "form",
                "input",
                "button",
                "img",
                "iframe",
                "video",
                "audio",
                "svg"
            ]):

                stats["akasa_links_preserved"] += 1

                continue

            link.decompose()

            stats["akasa_links_removed"] += 1

    return stats


# Generate normalized content fingerprint
def generate_content_fingerprint(text):

    normalized_text = " ".join(
        text.split()
    )

    return hashlib.sha256(
        normalized_text.encode("utf-8")
    ).hexdigest()


# Remove reviewed Star Air recruitment content
def clean_star_air_html(soup, filename=None):

    stats = Counter()

    # Apply cleaning only to the reviewed document
    if filename != STAR_AIR_TARGET_FILENAME:

        stats["star_air_documents_skipped"] += 1

        return stats

    containers = soup.select(
        "#myTabContent #Ftab2-pane"
    )

    stats["star_air_containers_checked"] += len(
        containers
    )

    # Handle previously cleaned documents
    if not containers:

        return stats

    # Preserve unexpected document structures
    if len(containers) != 1:

        stats["star_air_manual_review_required"] += 1

        return stats

    container = containers[0]

    # Confirm protected passenger policy sections
    protected_sections = [
        "Ftab1-pane",
        "Ftab3-pane",
        "Ftab4-pane"
    ]

    for section_id in protected_sections:

        matches = soup.select(
            f"#myTabContent #{section_id}"
        )

        if len(matches) != 1:

            stats["star_air_manual_review_required"] += 1

            return stats

    # Extract recruitment section content
    text = container.get_text(
        " ", strip=True
    )

    normalized_text = text.casefold()

    # Confirm recruitment-related content
    required_markers = [
        "fraudulent claims disclaimer",
        "job seekers",
        "recruitment",
        "employment",
        "fraudsters"
    ]

    recruitment_confirmed = all(
        marker in normalized_text
        for marker in required_markers
    )

    # Check for protected HTML elements
    protected_elements = container.find_all([
        "table",
        "form",
        "input",
        "button",
        "iframe",
        "img",
        "video",
        "audio",
        "svg",
        "a"
    ])

    # Confirm reviewed section heading
    heading = container.find("h2")

    heading_confirmed = (
        heading is not None
        and heading.get_text(
            " ", strip=True
        ).casefold() == "fraudulent claims disclaimer"
    )

    # Generate current content fingerprint
    current_hash = generate_content_fingerprint(
        text
    )

    # Verify exact reviewed normalized content
    fingerprint_confirmed = (
        current_hash == STAR_AIR_RECRUITMENT_HASH
    )

    # Remove only the reviewed recruitment section
    if (
        recruitment_confirmed
        and heading_confirmed
        and not protected_elements
        and fingerprint_confirmed
    ):

        stats["star_air_fingerprint_matches"] += 1

        stats["star_air_recruitment_containers_removed"] += 1

        stats["star_air_recruitment_characters"] += len(
            text
        )

        container.decompose()

    else:

        stats["star_air_manual_review_required"] += 1

        if not fingerprint_confirmed:

            stats["star_air_fingerprint_mismatches"] += 1

    return stats


# Apply airline-specific cleaning rules
def _clean_airline_html_base(
    soup,
    airline,
    filename=None
):

    stats = Counter()

    if airline == "Air_India":

        stats.update(
            clean_air_india_html(soup)
        )

    elif airline == "SpiceJet":

        stats.update(
            clean_spicejet_html(soup)
        )

    elif airline == "Akasa_Air":

        stats.update(
            clean_akasa_air_html(soup)
        )

    elif airline == "Star_Air":

        stats.update(
            clean_star_air_html(
                soup,
                filename=filename
            )
        )

    return soup, dict(stats)

def clean_akasa_cross_airline_links(soup, filename=None):

    from urllib.parse import urlparse
    from collections import Counter

    stats = {
        "akasa_cross_airline_links_removed": 0
    }

    target_documents = {
        "Akasa_Air_Conditions_of_Carriage_Domestic.html",
        "Akasa_Air_Conditions_of_Carriage_International.html"
    }

    if filename not in target_documents:
        return soup, stats

    # Identify reviewed hyperlinks
    reviewed_labels = Counter([
        "on",
        "online flight booking",
        "International to international Connected Segment (for instance:",
        "",
        "In case of delay or cancellation of a flight operated as a part of Connected Segments",
        "",
        "Unconnected Segments",
        "",
        "Times and Schedules Not Guaranteed",
        "",
        "Refusal of entry",
        "Delay in Carriage of Customers"
    ])

    suspicious_links = []

    for link in soup.find_all("a", href=True):

        domain = (
            urlparse(link["href"]).hostname or ""
        ).lower()

        if (
            domain == "goindigo.in"
            or domain.endswith(".goindigo.in")
        ):

            suspicious_links.append(link)

    # Allow repeated cleaning
    if not suspicious_links:
        return soup, stats

    actual_labels = Counter(
        link.get_text(" ", strip=True)
        for link in suspicious_links
    )

    # Reject unexpected hyperlink changes
    if (
        len(suspicious_links) != 12
        or actual_labels != reviewed_labels
    ):

        raise ValueError(
            "Akasa cross-airline links require manual review"
        )

    # Protect passenger policy content
    for link in suspicious_links:

        if (
            link.parent.name != "span"
            or link.find_parent("table") is not None
            or link.find([
                "img",
                "button",
                "input",
                "video",
                "audio",
                "iframe",
                "svg"
            ])
        ):

            raise ValueError(
                "Unexpected Akasa hyperlink structure"
            )

    original_text = soup.get_text()

    # Remove hyperlinks but retain their content
    for link in suspicious_links:

        link.unwrap()

        stats[
            "akasa_cross_airline_links_removed"
        ] += 1

    # Verify visible text preservation
    if soup.get_text() != original_text:

        raise ValueError(
            "Akasa hyperlink text preservation failed"
        )

    return soup, stats

def clean_airline_html(soup, airline, filename=None):

    soup, stats = _clean_airline_html_base(
        soup,
        airline,
        filename
    )

    if airline == "Akasa_Air":

        soup, link_stats = clean_akasa_cross_airline_links(
            soup,
            filename
        )

        stats.update(link_stats)

    return soup, stats
