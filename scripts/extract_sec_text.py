
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MANIFEST_FILE = PROJECT_ROOT / "data/processed/sec_download_manifest.json"
OUTPUT_DIR = PROJECT_ROOT / "data/processed/filings"
EXTRACTION_MANIFEST = PROJECT_ROOT / "data/processed/sec_extraction_manifest.json"

BLOCK_TAGS = {
    "address", "article", "blockquote", "caption", "dd", "div", "dl", "dt",
    "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5",
    "h6", "header", "li", "main", "ol", "p", "section", "ul",
}

REMOVE_TAGS = {
    "script", "style", "noscript", "svg", "ix:header", "ix:hidden",
}


def calculate_sha256(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def normalize_inline_text(text: str) -> str:
    text = text.replace("\xa0", " ").replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def render_node_contents(element: Tag) -> str:
    return "".join(render_node(child) for child in element.children)


def render_table(table: Tag) -> str:
    rows = []

    for row in table.find_all("tr"):
        if row.find_parent("table") is not table:
            continue

        cells = [
            cell for cell in row.find_all(["td", "th"])
            if cell.find_parent("tr") is row
            and cell.find_parent("table") is table
        ]

        values = [
            normalize_inline_text(render_node_contents(cell))
            for cell in cells
        ]

        if any(values):
            rows.append(" | ".join(values))

    return "\n" + "\n".join(rows) + "\n"


def render_node(node) -> str:
    if isinstance(node, NavigableString):
        return str(node)

    if not isinstance(node, Tag):
        return ""

    name = node.name.lower()

    if name in REMOVE_TAGS:
        return ""

    if name == "br":
        return "\n"

    if name == "table":
        return render_table(node)

    content = render_node_contents(node)

    if name in BLOCK_TAGS:
        return "\n" + content + "\n"

    return content


def clean_html(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    for element in soup.find_all(list(REMOVE_TAGS)):
        element.decompose()

    raw_text = render_node(soup)
    raw_text = raw_text.replace("\xa0", " ").replace("\u200b", "")

    lines = []

    for line in raw_text.splitlines():
        line = re.sub(r"[ \t\f\v]+", " ", line).strip()

        if line:
            lines.append(line)
        elif lines and lines[-1] != "":
            lines.append("")

    return "\n".join(lines).strip()


def extract_document(filing: dict) -> dict:
    source_path = PROJECT_ROOT / filing["local_path"]

    if not source_path.exists():
        raise FileNotFoundError(f"Original filing not found: {source_path}")

    ticker = filing["ticker"]
    accession = filing["accession_number"]

    output_dir = OUTPUT_DIR / ticker
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"{accession}.txt"

    html = source_path.read_text(
        encoding="utf-8",
        errors="replace",
    )

    extracted_text = clean_html(html)

    if len(extracted_text) < 1000:
        raise ValueError(f"Extracted text is unexpectedly short: {ticker}")

    output_path.write_text(extracted_text, encoding="utf-8")

    return {
        "company": filing["company"],
        "ticker": ticker,
        "cik": filing["cik"],
        "form": filing["form"],
        "accession_number": accession,
        "filing_date": filing["filing_date"],
        "report_date": filing["report_date"],
        "source_url": filing["filing_url"],
        "source_html_path": filing["local_path"],
        "extracted_text_path": str(output_path.relative_to(PROJECT_ROOT)),
        "source_sha256": filing["sha256"],
        "extracted_text_sha256": calculate_sha256(extracted_text),
        "extracted_characters": len(extracted_text),
        "extracted_words": len(extracted_text.split()),
        "extracted_lines": len(extracted_text.splitlines()),
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "extraction_status": "success",
    }


def main():
    with MANIFEST_FILE.open(encoding="utf-8") as file:
        filings = json.load(file)

    results = []

    for filing in filings:
        print(f"\nExtracting {filing['ticker']}...")
        result = extract_document(filing)
        results.append(result)

        print(f"Characters: {result['extracted_characters']:,}")
        print(f"Words: {result['extracted_words']:,}")
        print(f"Lines: {result['extracted_lines']:,}")
        print(f"Output: {result['extracted_text_path']}")

    EXTRACTION_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    EXTRACTION_MANIFEST.write_text(
        json.dumps(results, indent=2),
        encoding="utf-8",
    )

    print("\n========== EXTRACTION SUMMARY ==========")
    print(f"Documents processed: {len(results)}")
    print(f"Successful extractions: {len(results)}")
    print(f"Manifest: {EXTRACTION_MANIFEST}")
    print("========================================")


if __name__ == "__main__":
    main()
