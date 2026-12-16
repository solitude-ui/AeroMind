# ============================================================
# AEROMIND - COMMON AIRLINE POLICY VALIDATOR
# Shared validation functions for all airlines
# ============================================================

import json
import re
import hashlib
import unicodedata

from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from pypdf import PdfReader


# 1. Configure project paths

PROJECT_ROOT = Path(__file__).resolve().parents[4]

DOCUMENTS_ROOT = PROJECT_ROOT / "documents"

DATA_ROOT = PROJECT_ROOT / "backend" / "data"

REVIEW_ROOT = DATA_ROOT / "policy_condition_reviews"

OUTPUT_ROOT = DATA_ROOT / "verified_airline_policies"

OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)


# 2. Define supported airlines and categories

AIRLINES = [
    "Air_India",
    "Alliance_Air",
    "Air_India_Express",
    "IndiGo",
    "Akasa_Air",
    "Star_Air",
    "Fly91",
    "SpiceJet",
    "Vistara"
]

CATEGORIES = [
    "baggage",
    "cancellation_refund",
    "checkin",
    "travel_faqs"
]


# 3. Normalize text for source comparison

def normalize_text(text):

    text = unicodedata.normalize(
        "NFKC", str(text or "")
    )

    text = text.replace("\u200b", "")

    text = re.sub(r"\s+", " ", text)

    return text.strip().casefold()


# 4. Generate unique identifiers

def generate_id(*values):

    content = "|".join(str(value) for value in values)

    return hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()


# 5. Calculate original document hash

def calculate_hash(path):

    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


# 6. Read JSON files safely

def load_json(path):

    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(path)

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


# 7. Save JSON output

def save_json(path, data):

    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary = path.with_suffix(".json.tmp")

    temporary.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    temporary.replace(path)

    return path


# 8. Discover original airline documents

def discover_documents(airline):

    documents = []

    for category in CATEGORIES:

        folder = DOCUMENTS_ROOT / category / airline

        if not folder.exists():
            continue

        for path in sorted(folder.rglob("*")):

            if not path.is_file():
                continue

            if path.suffix.lower() not in [
                ".pdf", ".html", ".htm", ".txt"
            ]:
                continue

            documents.append({
                "airline": airline,
                "category": category,
                "filename": path.name,
                "path": str(path),
                "file_hash": calculate_hash(path)
            })

    return documents


# 9. Extract original PDF and HTML content

def extract_document(path):

    path = Path(path)

    extension = path.suffix.lower()

    result = {
        "filename": path.name,
        "file_hash": calculate_hash(path),
        "text": "",
        "pages": [],
        "tables": [],
        "source_url_candidate": None
    }

    if extension == ".pdf":

        reader = PdfReader(str(path))

        for index, page in enumerate(reader.pages):

            text = page.extract_text() or ""

            result["pages"].append({
                "page_number": index + 1,
                "text": text
            })

        result["text"] = "\n".join(
            page["text"]
            for page in result["pages"]
        )

    elif extension in [".html", ".htm"]:

        soup = BeautifulSoup(
            path.read_bytes(),
            "html.parser"
        )

        canonical = soup.find(
            "link",
            rel="canonical"
        )

        if canonical:
            result["source_url_candidate"] = (
                canonical.get("href")
            )

        for tag in soup.find_all([
            "script",
            "style",
            "noscript",
            "svg",
            "nav",
            "header",
            "footer"
        ]):
            tag.decompose()

        for index, table in enumerate(
            soup.find_all("table"),
            start=1
        ):

            result["tables"].append({
                "table_index": index,
                "rows": expand_html_table(table)
            })

        result["text"] = soup.get_text(
            separator="\n",
            strip=True
        )

    elif extension == ".txt":

        result["text"] = path.read_text(
            encoding="utf-8",
            errors="replace"
        )

    else:
        raise ValueError(
            f"Unsupported document: {path}"
        )

    result["characters"] = len(result["text"])

    result["extraction_success"] = bool(
        result["text"].strip()
    )

    return result


# 10. Preserve HTML table row and column relationships

def expand_html_table(table):

    grid = {}

    rows = [
        row for row in table.find_all("tr")
        if row.find_parent("table") is table
    ]

    for row_index, row in enumerate(rows):

        column_index = 0

        cells = row.find_all(
            ["td", "th"],
            recursive=False
        )

        for cell in cells:

            while (row_index, column_index) in grid:
                column_index += 1

            text = cell.get_text(" ", strip=True)

            try:
                rowspan = int(cell.get("rowspan", 1))
                colspan = int(cell.get("colspan", 1))
            except (ValueError, TypeError):
                raise ValueError("Invalid table span")

            if rowspan == 0:
                rowspan = len(rows) - row_index

            if rowspan < 1 or colspan < 1:
                raise ValueError("Invalid table span")

            for r in range(
                row_index,
                row_index + rowspan
            ):

                for c in range(
                    column_index,
                    column_index + colspan
                ):

                    if (r, c) in grid:
                        raise ValueError(
                            "Overlapping table cells"
                        )

                    grid[(r, c)] = {
                        "text": text,
                        "source_row": row_index + 1,
                        "source_column": column_index + 1,
                        "rowspan": rowspan,
                        "colspan": colspan
                    }

            column_index += colspan

    if not grid:
        return []

    row_count = max(r for r, c in grid) + 1

    column_count = max(c for r, c in grid) + 1

    return [
        [
            grid.get((r, c))
            for c in range(column_count)
        ]
        for r in range(row_count)
    ]


# 11. Verify source text evidence

def verify_text_evidence(evidence, source_text):

    evidence = normalize_text(evidence)

    source_text = normalize_text(source_text)

    if not evidence or not source_text:
        return False

    return evidence in source_text


# 12. Verify exact table cell evidence

def verify_table_cell(
    rows,
    row_number,
    column_number,
    expected_value
):

    if row_number < 1 or column_number < 1:
        return False

    try:

        cell = rows[row_number - 1][column_number - 1]

        if cell is None:
            return expected_value is None

        if expected_value is None:
            return False

        return normalize_text(
            cell["text"]
        ) == normalize_text(expected_value)

    except (IndexError, KeyError, TypeError):

        return False


# 13. Validate official source domain

def validate_source_url(url, allowed_domains):

    if not url:
        return False

    try:

        parsed = urlparse(url)

        hostname = (parsed.hostname or "").lower()

        if parsed.scheme != "https":
            return False

        if parsed.username or parsed.password:
            return False

        return any(
            hostname == domain.lower()
            or hostname.endswith("." + domain.lower())
            for domain in allowed_domains
        )

    except ValueError:

        return False


# 14. Handle missing and ambiguous values

def classify_policy_value(value):

    if value is None:
        return "NOT_SPECIFIED"

    text = normalize_text(value)

    if not text:
        return "NOT_SPECIFIED"

    if text in ["-", "--", "\u2013", "\u2014"]:
        return "AMBIGUOUS_DASH"

    if text in ["n/a", "na", "not applicable"]:
        return "NOT_APPLICABLE"

    if text in ["nil", "free", "no charge"]:
        return "EXPLICIT_NO_CHARGE_OR_ALLOWANCE"

    if re.search(r"\d", text):
        return "NUMERIC_VALUE_PRESENT"

    return "TEXT_VALUE"


# 15. Identify explicit currency information

def extract_currencies(text):

    text = str(text or "").upper()

    currencies = re.findall(
        r"\b(?:INR|USD|CAD|EUR|GBP|AED|"
        r"SAR|SGD|AUD|QAR|OMR|KWD|BHD)\b",
        text
    )

    if "\u20b9" in text:
        currencies.append("INR")

    return sorted(set(currencies))


# 16. Identify explicit charging units

def extract_charging_units(text):

    text = normalize_text(text)

    units = []

    patterns = {
        "per_kg": r"(?:per|/)\s*kg\b",
        "per_lb": r"(?:per|/)\s*lb\b",
        "per_piece": r"(?:per|/)\s*piece\b",
        "per_item": r"(?:per|/)\s*item\b",
        "per_passenger": r"(?:per|/)\s*passenger\b",
        "per_sector": r"(?:per|/)\s*sector\b",
        "per_coupon": r"(?:per|/)\s*coupon\b"
    }

    for unit, pattern in patterns.items():

        if re.search(pattern, text):
            units.append(unit)

    if re.search(r"\bkg\s*/\s*lb\b", text):
        units.append("KG_LB_REQUIRES_INTERPRETATION")

    return sorted(set(units))


# 17. Validate structured policy records

def validate_policy_record(record, airline):

    issues = []

    if record.get("airline") != airline:
        issues.append("AIRLINE_MISMATCH")

    if record.get("category") not in CATEGORIES:
        issues.append("INVALID_CATEGORY")

    if not record.get("record_id"):
        issues.append("MISSING_RECORD_ID")

    if not record.get("text", "").strip():
        issues.append("MISSING_POLICY_TEXT")

    references = record.get("source_references", [])

    if not references:
        issues.append("MISSING_SOURCE_REFERENCES")

    for reference in references:

        if not reference.get("source_url"):
            issues.append("MISSING_SOURCE_URL")

        if not reference.get("source_text"):
            issues.append("MISSING_SOURCE_EVIDENCE")

    return {
        "structurally_valid": not issues,
        "issues": sorted(set(issues)),
        "semantic_verification_completed": False
    }


# 18. Detect duplicate record identifiers

def find_duplicate_ids(records):

    counts = Counter(
        record.get("record_id")
        for record in records
    )

    return [
        record_id
        for record_id, count in counts.items()
        if count > 1
    ]


# 19. Detect potentially conflicting answers

def detect_conflicts(records):

    groups = {}

    for record in records:

        question = normalize_text(
            record.get("question")
        )

        answer = normalize_text(
            record.get("answer")
        )

        if not question or not answer:
            continue

        conditions = record.get("conditions", [])

        scope = normalize_text(
            json.dumps(
                conditions,
                ensure_ascii=False,
                sort_keys=True
            )
        )

        key = (
            record.get("airline"),
            record.get("category"),
            question,
            scope
        )

        groups.setdefault(key, []).append(record)

    conflicts = []

    for group in groups.values():

        answers = {
            normalize_text(record.get("answer"))
            for record in group
        }

        if len(answers) > 1:

            conflicts.append({
                "question": group[0].get("question"),
                "record_ids": [
                    record.get("record_id")
                    for record in group
                ],
                "status": "POTENTIAL_CONFLICT"
            })

    return conflicts


# 20. Generate common verification summary

def build_summary(
    airline,
    documents,
    records,
    unresolved,
    errors
):

    return {
        "airline": airline,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "documents": len(documents),
        "document_categories": dict(Counter(
            document["category"]
            for document in documents
        )),
        "policy_records": len(records),
        "policy_categories": dict(Counter(
            record.get("category")
            for record in records
        )),
        "unresolved_records": len(unresolved),
        "duplicate_ids": find_duplicate_ids(records),
        "potential_conflicts": detect_conflicts(records),
        "errors": errors,
        "gemini_api_calls": 0,
        "embeddings_generated": False,
        "semantic_verification_completed": False,
        "production_ready": False
    }


# 21. Shared RAG answer safeguards

ANSWER_VALIDATION_RULES = [
    "Use evidence from the requested airline only.",
    "Preserve route and travel scope.",
    "Preserve cabin class and fare brand.",
    "Preserve policy conditions and exceptions.",
    "Do not interpret missing values as zero.",
    "Do not interpret ambiguous dashes as free.",
    "Do not guess currency or charging units.",
    "Do not treat historical policies as current.",
    "Ask for missing passenger or itinerary details.",
    "Do not invent unsupported policy information.",
    "Include relevant official source citations.",
    "Distinguish saved snapshots from live policies."
]


# 22. Run basic validator self-tests

if __name__ == "__main__":

    assert normalize_text("  Air   India ") == "air india"

    assert classify_policy_value(None) == "NOT_SPECIFIED"

    assert classify_policy_value("-") == "AMBIGUOUS_DASH"

    assert extract_currencies("USD 100") == ["USD"]

    assert "per_kg" in extract_charging_units(
        "INR 900 per kg"
    )

    assert verify_text_evidence(
        "15 kg",
        "Baggage allowance is 15 kg"
    )

    assert validate_source_url(
        "https://www.airindia.com/policy",
        ["airindia.com"]
    )

    assert not validate_source_url(
        "https://airindia.com.example.org/policy",
        ["airindia.com"]
    )

    sample = BeautifulSoup(
        "<table>"
        "<tr><td rowspan='2'>India</td>"
        "<td>China</td></tr>"
        "<tr><td>Japan</td></tr>"
        "</table>",
        "html.parser"
    )

    rows = expand_html_table(sample.table)

    assert verify_table_cell(rows, 2, 1, "India")

    assert verify_table_cell(rows, 2, 2, "Japan")

    print("=" * 60)
    print("AEROMIND COMMON POLICY VALIDATOR")
    print("=" * 60)

    print("Project root:", PROJECT_ROOT)
    print("Documents root:", DOCUMENTS_ROOT)
    print("Output root:", OUTPUT_ROOT)
    print("Supported airlines:", len(AIRLINES))
    print("Supported categories:", len(CATEGORIES))
    print("All basic validator self-tests passed!")
    print("Gemini API calls: 0")
    print("Common validator ready!")
