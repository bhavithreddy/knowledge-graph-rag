
import tiktoken

from kg_rag.ingestion.chunking import (
    DocumentBlock,
    chunk_document_blocks,
    parse_document_blocks,
)


def test_chunks_paragraphs_with_token_limit():
    text = (
        "Revenue increased because of strong demand. " * 150
    )

    blocks = parse_document_blocks(text)

    chunks = chunk_document_blocks(
        blocks,
        target_tokens=50,
        max_tokens=60,
        overlap_tokens=10,
    )

    assert len(chunks) > 1
    assert all(chunk.chunk_type == "text" for chunk in chunks)
    assert all(chunk.token_count <= 60 for chunk in chunks)


def test_preserves_source_provenance():
    text = "The company generated strong revenue growth.\n"
    blocks = parse_document_blocks(text)

    chunks = chunk_document_blocks(
        blocks,
        metadata={"ticker": "MSFT", "section": "item_7"},
    )

    assert len(chunks) == 1
    assert chunks[0].metadata["ticker"] == "MSFT"
    assert chunks[0].metadata["section"] == "item_7"

    span = chunks[0].source_spans[0]

    assert text[span.start_char:span.end_char] == text


def test_splits_table_at_row_boundaries():
    text = (
        "| Year Ended | 2026 | 2025\n"
        "| Revenue | 100 | 90\n"
        "| Expenses | 50 | 45\n"
        "| Net Income | 50 | 45\n"
    )

    blocks = parse_document_blocks(text)

    chunks = chunk_document_blocks(
        blocks,
        target_tokens=15,
        max_tokens=30,
        overlap_tokens=0,
    )

    table_chunks = [
        chunk for chunk in chunks
        if chunk.chunk_type == "table"
    ]

    assert len(table_chunks) > 1
    assert all(chunk.token_count <= 30 for chunk in table_chunks)

    # Every source row remains present in the chunks.
    combined = "".join(chunk.text for chunk in table_chunks)

    for row in text.splitlines():
        assert row in combined


def test_repeats_recognized_table_header():
    text = (
        "| Year Ended | 2026 | 2025\n"
        "| Revenue | 100 | 90\n"
        "| Expenses | 50 | 45\n"
        "| Net Income | 50 | 45\n"
    )

    blocks = parse_document_blocks(text)

    chunks = chunk_document_blocks(
        blocks,
        target_tokens=15,
        max_tokens=30,
        overlap_tokens=0,
    )

    table_chunks = [
        chunk for chunk in chunks
        if chunk.chunk_type == "table"
    ]

    assert len(table_chunks) > 1

    assert any(
        chunk.metadata["repeated_header"]
        for chunk in table_chunks[1:]
    )


def test_preserves_source_ranges_for_repeated_headers():
    text = (
        "| Year Ended | 2026 | 2025\n"
        "| Revenue | 100 | 90\n"
        "| Expenses | 50 | 45\n"
        "| Net Income | 50 | 45\n"
    )

    blocks = parse_document_blocks(text)

    chunks = chunk_document_blocks(
        blocks,
        target_tokens=15,
        max_tokens=30,
        overlap_tokens=0,
    )

    repeated_chunks = [
        chunk for chunk in chunks
        if chunk.metadata["repeated_header"]
    ]

    assert repeated_chunks

    for chunk in repeated_chunks:
        assert len(chunk.source_spans) >= 2


def test_splits_unusually_long_table_row():
    text = "|" + (" verylongvalue" * 100) + " |\n"

    blocks = parse_document_blocks(text)

    chunks = chunk_document_blocks(
        blocks,
        target_tokens=20,
        max_tokens=25,
        overlap_tokens=0,
    )

    assert len(chunks) > 1
    assert all(chunk.token_count <= 25 for chunk in chunks)
    assert all(
        chunk.metadata.get("table_row_fragment")
        for chunk in chunks
    )


def test_ignores_page_and_navigation_markers():
    text = (
        "Table of Contents\n"
        "52\n"
        "Revenue increased during the year.\n"
    )

    blocks = parse_document_blocks(text)

    chunks = chunk_document_blocks(blocks)

    assert len(chunks) == 1
    assert chunks[0].text.strip() == (
        "Revenue increased during the year."
    )


def test_rejects_invalid_token_configuration():
    blocks = parse_document_blocks("Revenue increased.")

    try:
        chunk_document_blocks(
            blocks,
            target_tokens=100,
            max_tokens=50,
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError")
