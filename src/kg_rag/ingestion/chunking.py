
from dataclasses import dataclass
from typing import Literal
import re

from collections.abc import Sequence
from typing import Any

import tiktoken


BlockType = Literal[
    "heading",
    "paragraph",
    "table",
    "page_marker",
    "navigation_marker",
]


@dataclass(frozen=True)
class DocumentBlock:
    """
    Represents one structurally identified block
    from an SEC filing section.
    """

    block_type: BlockType
    text: str

    start_char: int
    end_char: int

    start_line: int
    end_line: int


PAGE_MARKER_RE = re.compile(
    r"^\s*\d{1,4}\s*$"
)

ITEM_HEADING_RE = re.compile(
    r"^\s*ITEM\s+\d{1,2}[A-Z]?\s*[.:]\s*\S.*$",
    re.IGNORECASE,
)

PART_HEADING_RE = re.compile(
    r"^\s*PART\s+[IVX]+\s*$",
    re.IGNORECASE,
)


def is_page_marker(line: str) -> bool:
    return bool(PAGE_MARKER_RE.fullmatch(line.strip()))


def is_navigation_marker(line: str) -> bool:
    return line.strip().lower() == "table of contents"


def is_table_line(line: str) -> bool:
    """
    Identify pipe-delimited SEC table rows.
    """

    stripped = line.strip()

    return "|" in stripped and len(stripped) > 1


def is_heading(line: str) -> bool:
    """
    Apply conservative heading detection.

    Detect:
    - SEC Item headings
    - Part headings
    - Short uppercase headings
    - Short title-case headings
    """

    stripped = line.strip()

    if not stripped:
        return False

    if ITEM_HEADING_RE.fullmatch(stripped):
        return True

    if PART_HEADING_RE.fullmatch(stripped):
        return True

    if "|" in stripped:
        return False

    if len(stripped) > 120:
        return False

    if stripped.endswith((".", ",", ";", ":")):
        return False

    # Uppercase headings such as:
    # CONSOLIDATED STATEMENTS OF CASH FLOWS
    if stripped.isupper() and any(char.isalpha() for char in stripped):
        return True

    # Title-case headings such as:
    # Opinion on the Financial Statements
    words = stripped.split()

    if (
        len(words) <= 12
        and len(words) >= 2
        and all(
            word[0].isupper()
            or word.lower() in {"of", "the", "and", "for", "on", "in"}
            for word in words
        )
    ):
        return True

    return False


def parse_document_blocks(text: str) -> list[DocumentBlock]:
    """
    Parse extracted SEC section text into
    structurally identified document blocks.

    Original character offsets and line numbers
    are preserved.
    """

    if not text:
        return []

    lines = text.splitlines(keepends=True)

    blocks: list[DocumentBlock] = []

    current_type: BlockType | None = None
    current_start_char: int | None = None
    current_end_char: int | None = None
    current_start_line: int | None = None
    current_end_line: int | None = None

    offset = 0

    def flush_current_block() -> None:
        nonlocal current_type
        nonlocal current_start_char
        nonlocal current_end_char
        nonlocal current_start_line
        nonlocal current_end_line

        if (
            current_type is not None
            and current_start_char is not None
            and current_end_char is not None
            and current_start_line is not None
            and current_end_line is not None
        ):
            blocks.append(
                DocumentBlock(
                    block_type=current_type,
                    text=text[
                        current_start_char:current_end_char
                    ],
                    start_char=current_start_char,
                    end_char=current_end_char,
                    start_line=current_start_line,
                    end_line=current_end_line,
                )
            )

        current_type = None
        current_start_char = None
        current_end_char = None
        current_start_line = None
        current_end_line = None

    for line_number, raw_line in enumerate(lines, start=1):
        line_start = offset

        line_content = raw_line.rstrip("\r\n")

        line_end = line_start + len(raw_line)

        offset += len(raw_line)

        stripped = line_content.strip()

        # Blank lines terminate the current block.
        if not stripped:
            if current_type != "table":
                flush_current_block()
            continue

        # Determine the structural type.
        if is_page_marker(line_content):
            detected_type: BlockType = "page_marker"

        elif is_navigation_marker(line_content):
            detected_type = "navigation_marker"

        elif is_heading(line_content):
            detected_type = "heading"

        elif is_table_line(line_content):
            detected_type = "table"

        else:
            detected_type = "paragraph"

        # Headings and page markers are standalone blocks.
        if detected_type in {"heading", "page_marker","navigation_marker"}:
            flush_current_block()

            blocks.append(
                DocumentBlock(
                    block_type=detected_type,
                    text=text[line_start:line_end],
                    start_char=line_start,
                    end_char=line_end,
                    start_line=line_number,
                    end_line=line_number,
                )
            )

            continue

        # Start a new block if the type changes.
        if current_type != detected_type:
            flush_current_block()

            current_type = detected_type
            current_start_char = line_start
            current_start_line = line_number

        current_end_char = line_end
        current_end_line = line_number

    # Flush the final block.
    flush_current_block()

    return blocks


@dataclass(frozen=True)
class SourceSpan:
    start_char: int
    end_char: int
    start_line: int
    end_line: int


@dataclass(frozen=True)
class DocumentChunk:
    text: str
    chunk_type: Literal["text", "table"]
    token_count: int
    source_spans: tuple[SourceSpan, ...]
    metadata: dict[str, Any]


def _token_count(text: str, encoding: Any) -> int:
    return len(encoding.encode(text))




def _find_chunk_end(
    text: str,
    start: int,
    token_limit: int,
    encoding: Any,
) -> int:
    """Find a character endpoint using token offsets."""

    remaining = text[start:]
    tokens = encoding.encode(remaining)

    if len(tokens) <= token_limit:
        return len(text)

    _, offsets = encoding.decode_with_offsets(tokens)

    end = start + offsets[token_limit]

    if end <= start:
        raise ValueError("Unable to determine a valid chunk boundary.")

    minimum_boundary = start + int((end - start) * 0.70)

    boundary = text.rfind(" ", minimum_boundary, end)

    if boundary == -1:
        boundary = text.rfind("\n", minimum_boundary, end)

    if boundary > start:
        end = boundary + 1

    return end






def _find_overlap_start(
    text: str,
    chunk_start: int,
    chunk_end: int,
    overlap_tokens: int,
    encoding: Any,
) -> int:
    """Calculate overlap using token offsets."""

    if overlap_tokens <= 0:
        return chunk_end

    chunk_text = text[chunk_start:chunk_end]
    tokens = encoding.encode(chunk_text)

    if not tokens:
        return chunk_end

    _, offsets = encoding.decode_with_offsets(tokens)

    overlap_start_token = max(
        0,
        len(tokens) - overlap_tokens,
    )

    overlap_start = (
        chunk_start + offsets[overlap_start_token]
    )

    return max(chunk_start + 1, overlap_start)




def _make_source_span(
    start_char: int,
    end_char: int,
    start_line: int,
    end_line: int,
) -> SourceSpan:
    return SourceSpan(
        start_char=start_char,
        end_char=end_char,
        start_line=start_line,
        end_line=end_line,
    )


def _coalesce_spans(
    spans: list[SourceSpan],
) -> tuple[SourceSpan, ...]:
    """Merge spans only when their source ranges are directly adjacent."""
    if not spans:
        return ()

    ordered = sorted(spans, key=lambda span: span.start_char)
    result = [ordered[0]]

    for span in ordered[1:]:
        previous = result[-1]

        if previous.end_char == span.start_char:
            result[-1] = SourceSpan(
                start_char=previous.start_char,
                end_char=span.end_char,
                start_line=previous.start_line,
                end_line=span.end_line,
            )
        else:
            result.append(span)

    return tuple(result)


def _chunk_text_block(
    block: DocumentBlock,
    target_tokens: int,
    overlap_tokens: int,
    encoding: Any,
    metadata: dict[str, Any],
) -> list[DocumentChunk]:
    text = block.text

    if not text.strip():
        return []

    chunks = []
    start = 0

    while start < len(text):
        end = _find_chunk_end(
            text,
            start,
            target_tokens,
            encoding,
        )

        chunk_text = text[start:end]

        spans = (
            _make_source_span(
                block.start_char + start,
                block.start_char + end,
                block.start_line + text[:start].count("\n"),
                block.start_line + text[:end].count("\n"),
            ),
        )

        chunks.append(
            DocumentChunk(
                text=chunk_text,
                chunk_type="text",
                token_count=_token_count(chunk_text, encoding),
                source_spans=spans,
                metadata=dict(metadata),
            )
        )

        if end == len(text):
            break

        next_start = _find_overlap_start(
            text,
            start,
            end,
            overlap_tokens,
            encoding,
        )

        if next_start <= start:
            next_start = end

        start = next_start

    return chunks


def _table_rows(block: DocumentBlock) -> list[tuple[str, SourceSpan]]:
    """Extract table rows with their original source positions."""
    rows = []
    offset = 0
    line_number = block.start_line

    for raw_line in block.text.splitlines(keepends=True):
        end = offset + len(raw_line)

        if raw_line.strip():
            rows.append(
                (
                    raw_line,
                    _make_source_span(
                        block.start_char + offset,
                        block.start_char + end,
                        line_number,
                        line_number,
                    ),
                )
            )

        offset = end
        line_number += 1

    return rows


def _detect_table_header_rows(
    rows: list[tuple[str, SourceSpan]],
) -> int:
    """Recognize common financial table header patterns."""
    if not rows:
        return 0

    first_row = rows[0][0].lower()

    if any(
        phrase in first_row
        for phrase in (
            "year ended",
            "years ended",
            "as of",
            "fiscal year",
        )
    ):
        return 1

    return 0


def _chunk_table_block(
    block: DocumentBlock,
    target_tokens: int,
    max_tokens: int,
    encoding: Any,
    metadata: dict[str, Any],
) -> list[DocumentChunk]:
    rows = _table_rows(block)

    if not rows:
        return []

    header_count = _detect_table_header_rows(rows)
    header_rows = rows[:header_count]
    data_rows = rows[header_count:]

    header_text = "".join(row[0] for row in header_rows)
    header_spans = [row[1] for row in header_rows]

    chunks = []
    current_rows: list[tuple[str, SourceSpan]] = []
    chunk_index = 0

    def emit(
        selected_rows: list[tuple[str, SourceSpan]],
        repeated_header: bool = False,
        row_fragment: bool = False,
    ) -> None:
        nonlocal chunk_index

        selected_text = header_text + "".join(
            row[0] for row in selected_rows
        )

        spans = header_spans + [
            row[1] for row in selected_rows
        ]

        chunk_metadata = dict(metadata)
        chunk_metadata["repeated_header"] = repeated_header

        if row_fragment:
            chunk_metadata["table_row_fragment"] = True

        chunks.append(
            DocumentChunk(
                text=selected_text,
                chunk_type="table",
                token_count=_token_count(selected_text, encoding),
                source_spans=_coalesce_spans(spans),
                metadata=chunk_metadata,
            )
        )

        chunk_index += 1

    for row_text, row_span in data_rows:
        candidate_rows = current_rows + [(row_text, row_span)]

        candidate_text = (
            header_text
            + "".join(row[0] for row in candidate_rows)
        )

        candidate_tokens = _token_count(candidate_text, encoding)

        if current_rows and candidate_tokens > target_tokens:
            emit(
                current_rows,
                repeated_header=chunk_index > 0 and bool(header_rows),
            )
            current_rows = []

        single_row_text = header_text + row_text

        if _token_count(single_row_text, encoding) > max_tokens:
            if current_rows:
                emit(
                    current_rows,
                    repeated_header=chunk_index > 0 and bool(header_rows),
                )
                current_rows = []

            # An unusually long row must be split into smaller fragments.
            row_start = 0

            while row_start < len(row_text):
                row_end = _find_chunk_end(
                    row_text,
                    row_start,
                    max_tokens,
                    encoding,
                )

                fragment = row_text[row_start:row_end]
                line_offset = row_text[:row_start].count("\n")

                fragment_span = SourceSpan(
                    start_char=row_span.start_char + row_start,
                    end_char=row_span.start_char + row_end,
                    start_line=row_span.start_line + line_offset,
                    end_line=row_span.start_line
                    + row_text[:row_end].count("\n"),
                )

                emit(
                    [(fragment, fragment_span)],
                    repeated_header=False,
                    row_fragment=True,
                )

                row_start = row_end

            continue

        current_rows.append((row_text, row_span))

    if current_rows:
        emit(
            current_rows,
            repeated_header=chunk_index > 0 and bool(header_rows),
        )

    # Handle a table consisting entirely of header rows.
    if not chunks and rows:
        full_text = "".join(row[0] for row in rows)
        spans = [row[1] for row in rows]

        if _token_count(full_text, encoding) <= max_tokens:
            chunks.append(
                DocumentChunk(
                    text=full_text,
                    chunk_type="table",
                    token_count=_token_count(full_text, encoding),
                    source_spans=_coalesce_spans(spans),
                    metadata=dict(metadata),
                )
            )

    return chunks


def chunk_document_blocks(
    blocks: Sequence[DocumentBlock],
    target_tokens: int = 800,
    max_tokens: int = 1000,
    overlap_tokens: int = 120,
    metadata: dict[str, Any] | None = None,
) -> list[DocumentChunk]:
    """
    Convert parsed document blocks into token-limited chunks.

    Text blocks are split with token overlap.
    Tables are split at row boundaries, repeating recognized headers.
    Page numbers and navigation markers are excluded.
    """
    if target_tokens <= 0 or max_tokens <= 0:
        raise ValueError("Token limits must be positive.")

    if target_tokens > max_tokens:
        raise ValueError(
            "target_tokens cannot exceed max_tokens."
        )

    if overlap_tokens < 0:
        raise ValueError("overlap_tokens cannot be negative.")

    if overlap_tokens >= target_tokens:
        raise ValueError(
            "overlap_tokens must be smaller than target_tokens."
        )

    encoding = tiktoken.get_encoding("cl100k_base")
    base_metadata = dict(metadata or {})
    result = []

    for block in blocks:
        if block.block_type in {
            "page_marker",
            "navigation_marker",
        }:
            continue

        if block.block_type == "table":
            result.extend(
                _chunk_table_block(
                    block,
                    target_tokens,
                    max_tokens,
                    encoding,
                    base_metadata,
                )
            )
        else:
            result.extend(
                _chunk_text_block(
                    block,
                    target_tokens,
                    overlap_tokens,
                    encoding,
                    base_metadata,
                )
            )

    return result

