import re

from pathlib import Path
from bs4 import BeautifulSoup

from backend.app.rag.html_cleaner import (
    clean_airline_html
)

from backend.app.rag.pdf_cleaner import (
    clean_airline_pdf
)

from backend.app.rag.chunking import (
    count_tokens
)


def clean_text(text):

    text = text.replace("\u00a0", " ")
    text = text.replace("\u200b", "")
    text = text.replace("\ufeff", "")
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    text = re.sub(r"[ \t]+", " ", text)

    lines = [
        line.strip()
        for line in text.splitlines()
    ]

    cleaned_lines = []

    boilerplate = {
        "skip to main content",
        "skip to content",
        "accept all cookies",
        "cookie settings",
        "back to top",
        "quick links",
        "let's stay connected",
        "all rights reserved"
    }

    for line in lines:

        if line.lower() in boilerplate:
            continue

        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)

    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def extract_clean_html(
    file_path,
    airline,
    filename
):

    soup = BeautifulSoup(
        file_path.read_text(
            encoding="utf-8",
            errors="replace"
        ),
        "html.parser"
    )

    # Apply reviewed airline-specific HTML cleaning
    soup, cleaning_stats = clean_airline_html(
        soup,
        airline=airline,
        filename=filename
    )

    if cleaning_stats:

        print(
            "HTML CLEANING:",
            filename,
            "|", cleaning_stats
        )

    # Stop if unexpected content requires review
    if cleaning_stats.get(
        "star_air_manual_review_required", 0
    ):

        raise ValueError(
            f"HTML cleaning requires manual review: {filename}"
        )

    # Remove common non-policy elements
    for tag in soup.find_all([
        "script",
        "style",
        "noscript",
        "iframe",
        "svg",
        "nav",
        "footer"
    ]):

        tag.decompose()

    # Preserve table rows and merged cell information
    for table in soup.find_all("table"):

        rows = []

        for row in table.find_all("tr"):

            if row.find_parent("table") is not table:
                continue

            cells = []

            for cell in row.find_all(
                ["th", "td"],
                recursive=False
            ):

                value = cell.get_text(
                    " ",
                    strip=True
                )

                rowspan = cell.get("rowspan", "1")
                colspan = cell.get("colspan", "1")

                if rowspan != "1":
                    value += f" [rowspan={rowspan}]"

                if colspan != "1":
                    value += f" [colspan={colspan}]"

                cells.append(value)

            if cells:
                rows.append(" | ".join(cells))

        replacement = soup.new_tag("pre")

        replacement.string = (
            "\n[TABLE]\n"
            + "\n".join(rows)
            + "\n[/TABLE]\n"
        )

        table.replace_with(replacement)

    # Preserve meaningful links
    for link in soup.find_all("a", href=True):

        label = link.get_text(" ", strip=True)
        href = link["href"]

        if label and href.startswith(
            ("https://", "http://")
        ):

            link.replace_with(
                f"{label} ({href})"
            )

    # Preserve complete body content
    body = soup.body or soup

    return clean_text(
        body.get_text("\n", strip=True)
    )


def preprocess_document(metadata, extracted):

    file_path = Path(metadata["file_path"])

    sections = extracted.get("sections", [])

    # Improve HTML extraction
    if file_path.suffix.lower() in {".html", ".htm"}:

        html_text = extract_clean_html(
            file_path,
            airline=metadata["airline"],
            filename=metadata["filename"]
        )

        if html_text:

            sections = [{
                "page_number": None,
                "section_title": extracted.get(
                    "title",
                    metadata["filename"]
                ),
                "content_type": "html_text",
                "text": html_text,
                "requires_semantic_review": True
            }]

    cleaned_sections = []

    # Clean each section and preserve its metadata
    for index, section in enumerate(sections):

        # Read original section text
        text = section.get("text", "")

        # Apply reviewed airline-specific PDF cleaning
        if file_path.suffix.lower() == ".pdf":

            text, cleaning_stats = clean_airline_pdf(
                text,
                airline=metadata["airline"],
                filename=metadata["filename"],
                page_number=section.get("page_number")
            )

            if cleaning_stats:

                print(
                    "PDF CLEANING:",
                    metadata["filename"],
                    "| Page:", section.get("page_number"),
                    "|", cleaning_stats
                )

            # Stop if unexpected content requires review
            if cleaning_stats.get(
                "alliance_manual_review_required", 0
            ):

                raise ValueError(
                    "PDF cleaning requires manual review: "
                    + metadata["filename"]
                )

        # Apply generic text cleaning
        text = clean_text(text)

        if not text:
            continue

        section_metadata = {
            key: value
            for key, value in section.items()
            if key not in {
                "text",
                "character_count"
            }
        }

        section_metadata.update({
            "section_index": index,
            "text": text,
            "character_count": len(text),
            "token_count": count_tokens(text),
            "verification_status": "PENDING",
            "retrieval_eligible": False,
            "requires_semantic_review": True
        })

        cleaned_sections.append(
            section_metadata
        )

    return cleaned_sections
