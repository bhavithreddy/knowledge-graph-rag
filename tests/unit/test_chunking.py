
from kg_rag.ingestion.chunking import parse_document_blocks


def test_detects_heading():
    text = "Consolidated Statements of Income\n"

    blocks = parse_document_blocks(text)

    assert len(blocks) == 1
    assert blocks[0].block_type == "heading"


def test_detects_paragraph():
    text = "The company operates in multiple business segments.\n"

    blocks = parse_document_blocks(text)

    assert len(blocks) == 1
    assert blocks[0].block_type == "paragraph"


def test_groups_table_rows_across_blank_lines():
    text = (
        "| Revenue | 100\n"
        "| Cost of revenue | 40\n"
        "\n"
        "| Net income | 60\n"
    )

    blocks = parse_document_blocks(text)

    assert len(blocks) == 1
    assert blocks[0].block_type == "table"
    assert "Revenue" in blocks[0].text
    assert "Net income" in blocks[0].text


def test_detects_page_marker():
    text = "52\n"

    blocks = parse_document_blocks(text)

    assert len(blocks) == 1
    assert blocks[0].block_type == "page_marker"


def test_preserves_character_offsets():
    text = (
        "Heading\n"
        "\n"
        "First paragraph.\n"
        "\n"
        "| Revenue | 100\n"
        "| Profit | 20\n"
    )

    blocks = parse_document_blocks(text)

    for block in blocks:
        assert text[block.start_char:block.end_char] == block.text


def test_preserves_line_numbers():
    text = (
        "Heading\n"
        "\n"
        "First paragraph.\n"
        "\n"
        "| Revenue | 100\n"
    )

    blocks = parse_document_blocks(text)

    assert blocks[0].start_line == 1
    assert blocks[1].start_line == 3
    assert blocks[2].start_line == 5


def test_sec_item_heading_with_pipe_is_not_table():
    text = "Item 1. | Business\n"

    blocks = parse_document_blocks(text)

    assert len(blocks) == 1
    assert blocks[0].block_type == "heading"


def test_detects_table_of_contents_as_navigation_marker():
    text = "Table of Contents\n"

    blocks = parse_document_blocks(text)

    assert len(blocks) == 1
    assert blocks[0].block_type == "navigation_marker"

def test_empty_document():
    assert parse_document_blocks("") == []
