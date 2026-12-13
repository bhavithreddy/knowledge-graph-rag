
from pathlib import Path
import os
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

from kg_rag.schemas.extraction import ChunkExtraction
from kg_rag.extraction.prompts import (
    SYSTEM_PROMPT,
    build_extraction_prompt,
)


class ExtractionError(Exception):
    """Raised when the LLM extraction request fails."""


class EvidenceValidationError(ExtractionError):
    """Raised when extracted evidence does not exist in the source text."""


def validate_evidence(
    extraction: ChunkExtraction,
    source_text: str,
) -> None:
    """Validate that every evidence quote exists in the source chunk."""

    for entity in extraction.entities:
        if entity.evidence_quote not in source_text:
            raise EvidenceValidationError(
                f"Entity evidence not found in source text: "
                f"{entity.evidence_quote!r}"
            )

    for relationship in extraction.relationships:
        if relationship.evidence_quote not in source_text:
            raise EvidenceValidationError(
                f"Relationship evidence not found in source text: "
                f"{relationship.evidence_quote!r}"
            )


class ExtractionClient:
    """OpenAI client for structured SEC filing entity extraction."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        max_retries: int = 2,
    ) -> None:

        project_root = Path(__file__).resolve().parents[3]
        env_file = project_root / ".env"

        load_dotenv(dotenv_path=env_file, override=False)

        self.api_key = api_key or os.getenv("OPENAI_API_KEY")

        if not self.api_key:
            raise ValueError(
                "OPENAI_API_KEY not found. "
                "Check your project-root .env file."
            )

        self.model = model or os.getenv(
            "OPENAI_MODEL",
            "gpt-6-luna",
        )

        self.max_retries = max_retries

        self.client = OpenAI(
            api_key=self.api_key,
            timeout=60.0,
            max_retries=self.max_retries,
        )

        self.last_usage: dict[str, Any] | None = None

    def extract_chunk(
        self,
        source_text: str,
        metadata: dict[str, Any] | None = None,
    ) -> ChunkExtraction:
        """Extract structured entities and relationships from one chunk."""

        if not source_text or not source_text.strip():
            raise ValueError("Source text cannot be empty.")

        metadata = metadata or {}

        # Match the exact seven parameters required by prompts.py.
        user_prompt = build_extraction_prompt(
            ticker=metadata.get("ticker", ""),
            company_name=metadata.get("company_name", ""),
            accession=metadata.get("accession", ""),
            section=metadata.get("section", ""),
            chunk_id=metadata.get("source_chunk_id", ""),
            chunk_type=metadata.get("chunk_type", "text"),
            chunk_text=source_text,
        )

        try:
            response = self.client.responses.parse(
                model=self.model,
                instructions=SYSTEM_PROMPT,
                input=user_prompt,
                text_format=ChunkExtraction,
                reasoning={"effort": "low"},
                max_output_tokens=12000,
            )

        except Exception as exc:
            raise ExtractionError(
                f"OpenAI extraction request failed: {exc}"
            ) from exc

        # Capture API token usage.
        self.last_usage = (
            response.usage.model_dump()
            if response.usage is not None
            else None
        )

        if response.status != "completed":
            raise ExtractionError(
                f"Extraction did not complete. "
                f"Response status: {response.status}"
            )

        if response.output_parsed is None:
            raise ExtractionError(
                "The model did not return a parsed structured response."
            )

        extraction: ChunkExtraction = response.output_parsed

        # Ensure extracted evidence is present in the original chunk.
        validate_evidence(
            extraction=extraction,
            source_text=source_text,
        )

        return extraction
