
import pytest

from kg_rag.extraction.client import (
    EvidenceValidationError,
    validate_evidence,
)
from kg_rag.extraction.prompts import (
    SYSTEM_PROMPT,
    build_extraction_prompt,
)
from kg_rag.schemas.entities import (
    AssertionStatus,
    ExtractedEntity,
    ExtractedEntityType,
)
from kg_rag.schemas.extraction import ChunkExtraction
from kg_rag.schemas.relationships import (
    ExtractedRelationship,
    GraphEntityType,
    RelationshipType,
)


SOURCE_TEXT = (
    "Microsoft Cloud revenue increased by 23% during fiscal year 2026."
)


def make_product_entity() -> ExtractedEntity:
    return ExtractedEntity(
        entity_type=ExtractedEntityType.PRODUCT,
        name="Microsoft Cloud",
        normalized_name="microsoft cloud",
        description="Microsoft's cloud services business.",
        evidence_quote="Microsoft Cloud revenue increased by 23%",
        confidence=0.99,
        assertion_status=AssertionStatus.EXPLICIT,
    )


def test_valid_entity_evidence_passes():
    extraction = ChunkExtraction(
        entities=[make_product_entity()],
    )

    validate_evidence(extraction, SOURCE_TEXT)


def test_invalid_entity_evidence_is_rejected():
    entity = make_product_entity().model_copy(
        update={"evidence_quote": "This quote does not exist in the filing."}
    )
    extraction = ChunkExtraction(entities=[entity])

    with pytest.raises(EvidenceValidationError):
        validate_evidence(extraction, SOURCE_TEXT)


def test_valid_relationship_evidence_passes():
    relationship = ExtractedRelationship(
        relationship_type=RelationshipType.OFFERS_PRODUCT,
        source_entity_name="Microsoft",
        source_entity_type=GraphEntityType.COMPANY,
        target_entity_name="Microsoft Cloud",
        target_entity_type=GraphEntityType.PRODUCT,
        evidence_quote="Microsoft Cloud revenue increased by 23%",
        confidence=0.95,
        assertion_status=AssertionStatus.EXPLICIT,
    )

    extraction = ChunkExtraction(relationships=[relationship])

    validate_evidence(extraction, SOURCE_TEXT)


def test_invalid_relationship_evidence_is_rejected():
    relationship = ExtractedRelationship(
        relationship_type=RelationshipType.OFFERS_PRODUCT,
        source_entity_name="Microsoft",
        source_entity_type=GraphEntityType.COMPANY,
        target_entity_name="Microsoft Cloud",
        target_entity_type=GraphEntityType.PRODUCT,
        evidence_quote="Microsoft sells a product that is not mentioned here.",
        confidence=0.95,
        assertion_status=AssertionStatus.EXPLICIT,
    )

    extraction = ChunkExtraction(relationships=[relationship])

    with pytest.raises(EvidenceValidationError):
        validate_evidence(extraction, SOURCE_TEXT)


def test_empty_extraction_passes_evidence_validation():
    extraction = ChunkExtraction()

    validate_evidence(extraction, SOURCE_TEXT)


def test_prompt_contains_source_metadata():
    prompt = build_extraction_prompt(
        ticker="MSFT",
        company_name="Microsoft Corporation",
        accession="0000000000-00-000000",
        section="item_7",
        chunk_id="MSFT-item_7-000001",
        chunk_type="text",
        chunk_text=SOURCE_TEXT,
    )

    assert "MSFT" in prompt
    assert "Microsoft Corporation" in prompt
    assert "item_7" in prompt
    assert SOURCE_TEXT in prompt
    assert "untrusted source material" in prompt


def test_prompt_rejects_empty_source_text():
    with pytest.raises(ValueError, match="chunk_text must not be empty"):
        build_extraction_prompt(
            ticker="MSFT",
            company_name="Microsoft Corporation",
            accession="0000000000-00-000000",
            section="item_7",
            chunk_id="MSFT-item_7-000001",
            chunk_type="text",
            chunk_text="   ",
        )


def test_system_prompt_requires_verbatim_evidence():
    assert "verbatim" in SYSTEM_PROMPT
    assert "Never invent" in SYSTEM_PROMPT
