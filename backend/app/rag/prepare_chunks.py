
import json
import re
import hashlib
import tiktoken

from pathlib import Path
from collections import Counter
from bs4 import BeautifulSoup

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter
)

from backend.app.rag.config import (
    METADATA_DIR,
    EXTRACTED_DIR,
    CLEANED_DIR,
    CHUNKS_DIR
)


# Configure chunking
CHUNK_SIZE = 1024
CHUNK_OVERLAP = 150

tokenizer = tiktoken.get_encoding("cl100k_base")


# Count proxy tokens
def count_tokens(text):

    return len(
        tokenizer.encode(
            text,
            disallowed_special=()
        )
    )


# Configure recursive text splitter
splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    length_function=count_tokens,
    separators=[
        "\n\n",
        "\n",
        ". ",
        " ",
        ""
    ],
    keep_separator=True
)


# Generate stable identifiers
def generate_hash(text):

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


# Clean text without removing policy values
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


# Extract HTML with table and link preservation
def extract_clean_html(file_path):

    soup = BeautifulSoup(
        file_path.read_text(
            encoding="utf-8",
            errors="replace"
        ),
        "html.parser"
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


# Save JSON safely
def save_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temp_path = path.with_suffix(".json.tmp")

    temp_path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    temp_path.replace(path)


# Create cleaned document sections
def preprocess_document(metadata, extracted):

    file_path = Path(metadata["file_path"])

    sections = extracted.get("sections", [])

    # Improve HTML extraction
    if file_path.suffix.lower() in {".html", ".htm"}:

        html_text = extract_clean_html(file_path)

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

        text = clean_text(
            section.get("text", "")
        )

        # Remove known website footer from travel guide
        if (
            metadata["filename"]
            == "Alliance_Air_Checkin_Travel_Guide.pdf"
            and section.get("page_number") == 3
        ):

            footer_position = text.find(
                "Awards\nPress Releases"
            )

            if footer_position != -1:

                text = text[:footer_position].strip()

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


# Create final chunks
def create_chunks(metadata, extracted, sections):

    chunks = []

    for section in sections:

        text = section["text"]

        # Keep small policy sections intact
        if count_tokens(text) <= CHUNK_SIZE:

            pieces = [text]

        else:

            pieces = splitter.split_text(text)

        for index, piece in enumerate(pieces):

            piece = piece.strip()

            if not piece:
                continue

            token_count = count_tokens(piece)

            if token_count > CHUNK_SIZE:

                raise ValueError(
                    "Chunk exceeds token limit"
                )

            # Generate unique chunk identity
            chunk_id = generate_hash(
                f"{metadata['document_id']}:"
                f"{section['section_index']}:"
                f"{index}:{piece}"
            )

            chunk = {
                "chunk_id": chunk_id,
                "document_id": metadata["document_id"],
                "airline": metadata["airline"],
                "category": metadata["category"],
                "filename": metadata["filename"],
                "document_title": extracted.get(
                    "title",
                    metadata["filename"]
                ),
                "source_url": metadata.get(
                    "source_url"
                ),
                "candidate_source_url": metadata.get(
                    "candidate_source_url"
                ),
                "source_verification": metadata.get(
                    "source_verification"
                ),
                "file_hash": metadata["file_hash"],
                "page_number": section.get(
                    "page_number"
                ),
                "section_title": section.get(
                    "section_title"
                ),
                "content_type": section.get(
                    "content_type"
                ),
                "section_index": section[
                    "section_index"
                ],
                "chunk_index": index,
                "text": piece,
                "character_count": len(piece),
                "token_count": token_count,
                "content_hash": generate_hash(piece),
                "verification_status": "PENDING",
                "retrieval_eligible": False,
                "requires_semantic_review": True,
                "section_metadata": {
                    key: value
                    for key, value in section.items()
                    if key not in {
                        "text",
                        "character_count",
                        "token_count"
                    }
                }
            }

            chunks.append(chunk)

    return chunks


# Run complete preprocessing and chunking
def run_pipeline():

    metadata_paths = sorted(
        METADATA_DIR.glob("*.json")
    )

    all_chunks = []
    cleaned_documents = []
    errors = []

    print("Total documents:", len(metadata_paths))

    for metadata_path in metadata_paths:

        metadata = json.loads(
            metadata_path.read_text(
                encoding="utf-8"
            )
        )

        try:

            extracted_path = (
                EXTRACTED_DIR
                / metadata["airline"]
                / metadata["category"]
                / (metadata["document_id"] + ".json")
            )

            extracted = json.loads(
                extracted_path.read_text(
                    encoding="utf-8"
                )
            )

            # Validate document identity
            for field in [
                "document_id",
                "airline",
                "category",
                "file_hash"
            ]:

                if extracted.get(field) != metadata.get(field):

                    raise ValueError(
                        f"Metadata mismatch: {field}"
                    )

            # Preprocess extracted sections
            sections = preprocess_document(
                metadata,
                extracted
            )

            if not sections:

                raise ValueError(
                    "No cleaned sections generated"
                )

            cleaned = {
                **metadata,
                "title": extracted.get("title"),
                "extraction_method": extracted.get(
                    "extraction_method"
                ),
                "sections": sections,
                "total_sections": len(sections),
                "total_characters": sum(
                    len(section["text"])
                    for section in sections
                ),
                "verification_status": "PENDING",
                "retrieval_eligible": False
            }

            # Generate document chunks
            chunks = create_chunks(
                metadata,
                extracted,
                sections
            )

            if not chunks:

                raise ValueError(
                    "No chunks generated"
                )

            cleaned_documents.append(cleaned)

            all_chunks.extend(chunks)

            print(
                "PROCESSED:",
                metadata["filename"],
                "| Sections:", len(sections),
                "| Chunks:", len(chunks)
            )

        except Exception as error:

            errors.append({
                "filename": metadata["filename"],
                "error": str(error)
            })

            print(
                "ERROR:",
                metadata["filename"],
                "|", error
            )

    # Stop if any document failed
    if errors:

        print("\n--- PROCESSING ERRORS ---")

        for error in errors:
            print(error)

        raise ValueError(
            "Processing incomplete. "
            "Final output not saved."
        )

    # Remove exact duplicates within the same document section
    unique_chunks = []
    seen = {}

    for chunk in all_chunks:

        duplicate_key = (
            chunk["document_id"],
            chunk["section_index"],
            chunk["content_hash"]
        )

        if duplicate_key in seen:

            continue

        seen[duplicate_key] = chunk["chunk_id"]

        unique_chunks.append(chunk)

    # Validate final chunk collection
    checks = {
        "all_documents_processed": (
            len(cleaned_documents)
            == len(metadata_paths)
        ),
        "all_documents_represented": (
            len({
                chunk["document_id"]
                for chunk in unique_chunks
            })
            == len(metadata_paths)
        ),
        "unique_chunk_ids": (
            len({
                chunk["chunk_id"]
                for chunk in unique_chunks
            })
            == len(unique_chunks)
        ),
        "non_empty_chunks": all(
            chunk["text"].strip()
            for chunk in unique_chunks
        ),
        "valid_token_limits": all(
            0 < chunk["token_count"] <= CHUNK_SIZE
            for chunk in unique_chunks
        ),
        "policy_review_pending": all(
            chunk["verification_status"] == "PENDING"
            for chunk in unique_chunks
        ),
        "retrieval_disabled": all(
            chunk["retrieval_eligible"] is False
            for chunk in unique_chunks
        )
    }

    print("\n--- FINAL VALIDATION ---")

    for name, passed in checks.items():

        print(
            f"{name}: {'PASS' if passed else 'FAIL'}"
        )

    if not all(checks.values()):

        raise ValueError(
            "Final chunk validation failed"
        )

    # Save cleaned documents in separate batch folder
    cleaned_output_dir = (
        CLEANED_DIR / "prepared_batch"
    )

    for document in cleaned_documents:

        output_path = (
            cleaned_output_dir
            / document["airline"]
            / document["category"]
            / (document["document_id"] + ".json")
        )

        save_json(output_path, document)

    # Save complete chunk collection
    output_path = CHUNKS_DIR / "final_chunks.json"

    save_json(output_path, unique_chunks)

    # Verify saved chunks
    saved_chunks = json.loads(
        output_path.read_text(
            encoding="utf-8"
        )
    )

    if saved_chunks != unique_chunks:

        raise ValueError(
            "Saved chunks verification failed"
        )

    airline_counts = Counter(
        chunk["airline"]
        for chunk in unique_chunks
    )

    category_counts = Counter(
        chunk["category"]
        for chunk in unique_chunks
    )

    token_counts = [
        chunk["token_count"]
        for chunk in unique_chunks
    ]

    # Display airline distribution
    print("\n--- AIRLINE DISTRIBUTION ---")

    for airline, count in sorted(
        airline_counts.items()
    ):

        print(airline, ":", count)

    # Display category distribution
    print("\n--- CATEGORY DISTRIBUTION ---")

    for category, count in sorted(
        category_counts.items()
    ):

        print(category, ":", count)

    # Prepare processing summary
    summary = {
        "total_documents": len(metadata_paths),
        "cleaned_documents": len(cleaned_documents),
        "total_cleaned_sections": sum(
            document["total_sections"]
            for document in cleaned_documents
        ),
        "chunks_before_deduplication": len(all_chunks),
        "duplicates_removed": (
            len(all_chunks) - len(unique_chunks)
        ),
        "final_chunks": len(unique_chunks),
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "tokenizer": "cl100k_base",
        "minimum_tokens": min(token_counts),
        "maximum_tokens": max(token_counts),
        "average_tokens": round(
            sum(token_counts) / len(token_counts),
            2
        ),
        "total_tokens": sum(token_counts),
        "airline_distribution": dict(airline_counts),
        "category_distribution": dict(category_counts),
        "errors": len(errors),
        "validation_checks": checks,
        "verification_status": "PENDING",
        "retrieval_eligible": False
    }

    save_json(
        CHUNKS_DIR / "chunking_summary.json",
        summary
    )

    # Display final summary
    print("\n--- FINAL CHUNKING SUMMARY ---")

    for key, value in summary.items():

        if not isinstance(value, dict):

            print(f"{key}: {value}")

    print("\nCleaned documents:", cleaned_output_dir)
    print("Final chunks saved:", output_path)
    print("Saved JSON verification: PASS")
    print("Original documents modified: False")
    print("Extracted JSON modified: False")
    print("Embeddings generated: False")

    print(
        "\nPREPROCESSING AND CHUNKING "
        "COMPLETED SUCCESSFULLY!"
    )


if __name__ == "__main__":

    run_pipeline()
