
from pathlib import Path
import json

from kg_rag.extraction.client import ExtractionClient
from kg_rag.ingestion.chunking import (
    parse_document_blocks,
    chunk_document_blocks,
)
from kg_rag.schemas.extraction import ExtractionRecord


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

TICKER = "MSFT"
COMPANY_NAME = "Microsoft Corporation"
ACCESSION = "0001193125-26-323660"

SECTION_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "sections"
    / TICKER
    / ACCESSION
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "extractions"
    / "pilot"
)

PROMPT_VERSION = "sec-entity-extraction-v2"

# Chunk numbers are one-based, matching the preview output.
PILOT_CHUNKS = {
    "item_7": 24,
    "item_8": 3,
}


# ---------------------------------------------------------
# 2. LOAD AND CHUNK SECTION DOCUMENTS
# ---------------------------------------------------------

def load_selected_chunk(section: str, chunk_number: int):
    """Load a section and return the selected chunk."""

    section_file = SECTION_DIR / f"{section}.txt"

    if not section_file.exists():
        raise FileNotFoundError(
            f"Section file not found: {section_file}"
        )

    text = section_file.read_text(encoding="utf-8")

    blocks = parse_document_blocks(text)

    chunks = chunk_document_blocks(
        blocks,
        target_tokens=800,
        max_tokens=1000,
        overlap_tokens=120,
        metadata={
            "ticker": TICKER,
            "company_name": COMPANY_NAME,
            "accession": ACCESSION,
            "section": section,
        },
    )

    if chunk_number < 1 or chunk_number > len(chunks):
        raise IndexError(
            f"Requested chunk {chunk_number} from {section}, "
            f"but only {len(chunks)} chunks exist."
        )

    selected_chunk = chunks[chunk_number - 1]

    print(f"\nSection: {section}")
    print(f"Total chunks: {len(chunks)}")
    print(f"Selected chunk: {chunk_number}")
    print(f"Chunk type: {selected_chunk.chunk_type}")
    print(f"Token count: {selected_chunk.token_count}")

    return selected_chunk


# ---------------------------------------------------------
# 3. RUN EXTRACTION FOR ONE CHUNK
# ---------------------------------------------------------

def extract_one_chunk(
    client: ExtractionClient,
    section: str,
    chunk_number: int,
):
    """Extract entities and relationships from one chunk."""

    chunk = load_selected_chunk(section, chunk_number)

    chunk_id = (
        f"{TICKER}-{ACCESSION}-{section}-{chunk_number:06d}"
    )

    metadata = {
        "ticker": TICKER,
        "company_name": COMPANY_NAME,
        "accession": ACCESSION,
        "section": section,
        "source_chunk_id": chunk_id,
        "chunk_type": chunk.chunk_type,
        "token_count": chunk.token_count,
    }

    print("\n" + "=" * 65)
    print(f"Starting extraction: {chunk_id}")
    print("=" * 65)

    extraction = client.extract_chunk(
        source_text=chunk.text,
        metadata=metadata,
    )

    # Wrap the extraction with source and model metadata.
    record = ExtractionRecord(
        source_chunk_id=chunk_id,
        ticker=TICKER,
        accession=ACCESSION,
        section=section,
        model_name=client.model,
        prompt_version=PROMPT_VERSION,
        extraction=extraction,
    )

    # Save the structured extraction result.
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = OUTPUT_DIR / f"{chunk_id}.json"

    output_file.write_text(
        record.model_dump_json(indent=2),
        encoding="utf-8",
    )

    # Display extraction summary.
    print("\nEXTRACTION SUMMARY")
    print("-" * 40)

    print(f"Entities extracted: {len(extraction.entities)}")
    print(
        f"Relationships extracted: "
        f"{len(extraction.relationships)}"
    )

    print(f"Model: {client.model}")
    print(f"Output file: {output_file}")

    print("\nTOKEN USAGE")
    print("-" * 40)

    if client.last_usage is not None:
        print(
            json.dumps(
                client.last_usage,
                indent=2,
            )
        )
    else:
        print("Usage information was not returned.")

    print("\nEXTRACTED ENTITIES")
    print("-" * 40)

    for index, entity in enumerate(extraction.entities, start=1):
        print(f"\nEntity {index}")
        print(entity.model_dump_json(indent=2))

    print("\nEXTRACTED RELATIONSHIPS")
    print("-" * 40)

    for index, relationship in enumerate(
        extraction.relationships,
        start=1,
    ):
        print(f"\nRelationship {index}")
        print(relationship.model_dump_json(indent=2))

    return record


# ---------------------------------------------------------
# 4. MAIN PILOT EXECUTION
# ---------------------------------------------------------

def main():
    print("=" * 65)
    print("KNOWLEDGE GRAPH RAG - EXTRACTION PILOT")
    print("=" * 65)

    print(f"Company: {COMPANY_NAME}")
    print(f"Ticker: {TICKER}")
    print(f"Model: gpt-6-luna")
    print(f"Selected chunks: {len(PILOT_CHUNKS)}")
    print("Maximum SDK retries: 0")

    # Disable automatic retries for this cost-controlled pilot.
    client = ExtractionClient(max_retries=0)

    completed = 0

    for section, chunk_number in PILOT_CHUNKS.items():
        extract_one_chunk(
            client=client,
            section=section,
            chunk_number=chunk_number,
        )

        completed += 1

    print("\n" + "=" * 65)
    print("PILOT COMPLETED")
    print("=" * 65)

    print(f"Successful API requests: {completed}")
    print(f"Results directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()

