import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_DIR = PROJECT_ROOT / "data" / "processed" / "filings"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "sections"
MANIFEST_PATH = PROJECT_ROOT / "data" / "processed" / "sec_sections_manifest.json"

TARGET_ITEMS = {"1", "1A", "7", "8", "15"}
# Match actual headings such as:
# Item 1. Business
# Item 1. | Business
# ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS ...
#
# A standalone label such as "Item 1" is deliberately not a match.
ITEM_HEADING_RE = re.compile(
    r"^\s*ITEM\s+"
    r"(?P<item>\d{1,2}[A-Z]?)"
    r"\s*[.:]\s*"
    r"(?:\|\s*)?"
    r"(?P<title>\S.*?)\s*$",
    re.IGNORECASE,
)

PART_I_RE = re.compile(r"^\s*PART\s+I\s*$", re.IGNORECASE)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def find_part_i_line(lines: list[str]) -> int:
    """Return the zero-based line index of the first PART I marker."""
    for index, line in enumerate(lines):
        if PART_I_RE.match(line.strip()):
            return index

    raise ValueError("Could not find the PART I marker in this filing.")


def find_item_headings(text: str) -> list[dict]:
    """Find top-level Item headings after PART I, with source offsets."""
    lines = text.splitlines(keepends=True)
    part_i_index = find_part_i_line(lines)

    headings = []
    char_offset = 0

    for line_index, line in enumerate(lines):
        line_without_newline = line.rstrip("\r\n")

        if line_index > part_i_index:
            match = ITEM_HEADING_RE.match(line_without_newline)

            if match:
                headings.append(
                    {
                        "item": match.group("item").upper(),
                        "title": match.group("title").strip(),
                        "line_start": line_index + 1,
                        "char_start": char_offset,
                    }
                )

        char_offset += len(line)

    return headings


def extract_target_sections(
    text: str,
    headings: list[dict],
) -> list[dict]:
    """Extract target Items, ending each at the next actual Item heading."""
    sections = []

    for index, heading in enumerate(headings):
        if heading["item"] not in TARGET_ITEMS:
            continue

        start = heading["char_start"]

        if index + 1 < len(headings):
            next_heading = headings[index + 1]
            end = next_heading["char_start"]
            end_line = next_heading["line_start"] - 1
            next_item = next_heading["item"]
        else:
            end = len(text)
            end_line = len(text.splitlines())
            next_item = None

        section_text = text[start:end]

        sections.append(
            {
                "item": heading["item"],
                "title": heading["title"],
                "start_line": heading["line_start"],
                "end_line": end_line,
                "start_char": start,
                "end_char": end,
                "next_item": next_item,
                "text": section_text,
            }
        )

    return sections


def process_filing(path: Path) -> dict:
    ticker = path.parent.name
    accession = path.stem

    original_text = path.read_text(encoding="utf-8")
    headings = find_item_headings(original_text)
    sections = extract_target_sections(original_text, headings)

    found_items = {section["item"] for section in sections}
    missing_items = TARGET_ITEMS - found_items

    output_directory = OUTPUT_DIR / ticker / accession
    output_directory.mkdir(parents=True, exist_ok=True)

    section_records = []

    for section in sections:
        item = section["item"]
        output_path = output_directory / f"item_{item.lower()}.txt"

        output_path.write_text(section["text"], encoding="utf-8")

        section_records.append(
            {
                "item": item,
                "title": section["title"],
                "start_line": section["start_line"],
                "end_line": section["end_line"],
                "start_char": section["start_char"],
                "end_char": section["end_char"],
                "next_item": section["next_item"],
                "word_count": len(section["text"].split()),
                "character_count": len(section["text"]),
                "sha256": sha256_text(section["text"]),
                "output_path": str(output_path.relative_to(PROJECT_ROOT)),
            }
        )

    return {
        "ticker": ticker,
        "accession": accession,
        "source_path": str(path.relative_to(PROJECT_ROOT)),
        "source_sha256": sha256_text(original_text),
        "detected_item_headings": [
            {
                "item": heading["item"],
                "title": heading["title"],
                "line": heading["line_start"],
            }
            for heading in headings
        ],
        "sections": section_records,
        "missing_target_items": sorted(missing_items),
        "status": "success" if not missing_items else "incomplete",
    }


def main() -> None:
    filing_paths = sorted(INPUT_DIR.glob("*/*.txt"))

    if not filing_paths:
        raise SystemExit(
            f"No extracted filing text files found under: {INPUT_DIR}"
        )

    results = []

    for path in filing_paths:
        print(f"\nProcessing {path.parent.name}...")

        try:
            result = process_filing(path)
            results.append(result)

            for section in result["sections"]:
                print(
                    f"  Item {section['item']:<2} "
                    f"lines {section['start_line']}-{section['end_line']} | "
                    f"{section['word_count']:,} words"
                )

            if result["missing_target_items"]:
                print(
                    "  WARNING: Missing target items:",
                    ", ".join(result["missing_target_items"]),
                )
            else:
                print("  All target sections detected.")

        except Exception as exc:
            print(f"  ERROR: {exc}")
            results.append(
                {
                    "ticker": path.parent.parent.name,
                    "accession": path.parent.name,
                    "source_path": str(path.relative_to(PROJECT_ROOT)),
                    "status": "error",
                    "error": str(exc),
                }
            )

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "target_items": sorted(TARGET_ITEMS),
        "filings_processed": len(results),
        "successful_filings": sum(
            result["status"] == "success" for result in results
        ),
        "filings": results,
    }

    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\n========== SECTION DETECTION SUMMARY ==========")
    print(f"Filings processed: {len(results)}")
    print(f"Successful filings: {manifest['successful_filings']}")
    print(f"Manifest: {MANIFEST_PATH.relative_to(PROJECT_ROOT)}")
    print("===============================================")


if __name__ == "__main__":
    main()