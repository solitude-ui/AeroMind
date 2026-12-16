import hashlib
import tiktoken

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter
)


CHUNK_SIZE = 1024


CHUNK_OVERLAP = 150


tokenizer = tiktoken.get_encoding("cl100k_base")


def count_tokens(text):

    return len(
        tokenizer.encode(
            text,
            disallowed_special=()
        )
    )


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


def generate_hash(text):

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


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
