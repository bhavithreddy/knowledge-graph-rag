
from collections import Counter
from pathlib import Path
import sys

import tiktoken

from kg_rag.ingestion.chunking import (
    chunk_document_blocks,
    parse_document_blocks,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SECTIONS_DIR = PROJECT_ROOT / "data" / "processed" / "sections"

TARGET_TOKENS = 800
MAX_TOKENS = 1000
OVERLAP_TOKENS = 120

encoding = tiktoken.get_encoding("cl100k_base")


def validate_section_file(path: Path) -> dict:
    source_text = path.read_text(encoding="utf-8")

    ticker = path.parent.parent.name
    accession = path.parent.name
    section = path.stem

    blocks = parse_document_blocks(source_text)

    chunks = chunk_document_blocks(
        blocks,
        target_tokens=TARGET_TOKENS,
        max_tokens=MAX_TOKENS,
        overlap_tokens=OVERLAP_TOKENS,
        metadata={
            "ticker": ticker,
            "accession": accession,
            "section": section,
        },
    )

    errors = []
    chunk_types = Counter()
    total_tokens = 0
    maximum_tokens = 0

    for index, chunk in enumerate(chunks):
        actual_tokens = len(encoding.encode(chunk.text))

        chunk_types[chunk.chunk_type] += 1
        total_tokens += actual_tokens
        maximum_tokens = max(maximum_tokens, actual_tokens)

        if not chunk.text.strip():
            errors.append(f"Chunk {index}: empty chunk")

        if actual_tokens != chunk.token_count:
            errors.append(
                f"Chunk {index}: token count mismatch "
                f"(stored={chunk.token_count}, actual={actual_tokens})"
            )

        if actual_tokens > MAX_TOKENS:
            errors.append(
                f"Chunk {index}: exceeds maximum "
                f"({actual_tokens} tokens)"
            )

        if not chunk.source_spans:
            errors.append(f"Chunk {index}: missing source spans")
            continue

        reconstructed_text = []

        for span in chunk.source_spans:
            if not (
                0 <= span.start_char < span.end_char
                <= len(source_text)
            ):
                errors.append(
                    f"Chunk {index}: invalid source range "
                    f"{span.start_char}:{span.end_char}"
                )
                continue

            if span.start_line < 1 or span.end_line < span.start_line:
                errors.append(
                    f"Chunk {index}: invalid line range"
                )
                continue

            reconstructed_text.append(
                source_text[span.start_char:span.end_char]
            )

        if not errors or not any(
            error.startswith(f"Chunk {index}:") for error in errors
        ):
            if "".join(reconstructed_text) != chunk.text:
                errors.append(
                    f"Chunk {index}: source reconstruction mismatch"
                )

    return {
        "ticker": ticker,
        "section": section,
        "blocks": len(blocks),
        "chunks": len(chunks),
        "text_chunks": chunk_types["text"],
        "table_chunks": chunk_types["table"],
        "tokens": total_tokens,
        "max_chunk_tokens": maximum_tokens,
        "errors": errors,
    }


def main() -> int:
    files = sorted(SECTIONS_DIR.glob("*/*/*.txt"))

    if not files:
        print(f"No section files found in: {SECTIONS_DIR}")
        return 1

    print(f"Discovered section files: {len(files)}")
    print(
        f"Chunk configuration: target={TARGET_TOKENS}, "
        f"max={MAX_TOKENS}, overlap={OVERLAP_TOKENS}"
    )
    print("-" * 90)

    results = []

    for path in files:
        result = validate_section_file(path)
        results.append(result)

        status = "PASS" if not result["errors"] else "FAIL"

        print(
            f"{status:4} | "
            f"{result['ticker']:5} | "
            f"{result['section']:8} | "
            f"blocks={result['blocks']:5} | "
            f"chunks={result['chunks']:5} | "
            f"text={result['text_chunks']:5} | "
            f"tables={result['table_chunks']:5} | "
            f"max_tokens={result['max_chunk_tokens']:4}"
        )

        for error in result["errors"]:
            print(f"       ERROR: {error}")

    total_chunks = sum(r["chunks"] for r in results)
    total_blocks = sum(r["blocks"] for r in results)
    total_tokens = sum(r["tokens"] for r in results)
    total_errors = sum(len(r["errors"]) for r in results)

    print("-" * 90)
    print("CORPUS VALIDATION SUMMARY")
    print(f"Files discovered:       {len(files)}")
    print(f"Files processed:        {len(results)}")
    print(f"Total document blocks:  {total_blocks}")
    print(f"Total chunks:           {total_chunks}")
    print(f"Total tokens:           {total_tokens:,}")
    print(f"Validation errors:      {total_errors}")

    if len(files) != 15:
        print("WARNING: Expected 15 SEC section files.")

    if total_errors:
        print("\nRESULT: VALIDATION FAILED")
        return 1

    print("\nRESULT: ALL CHUNKS PASSED VALIDATION")
    return 0


if __name__ == "__main__":
    sys.exit(main())
