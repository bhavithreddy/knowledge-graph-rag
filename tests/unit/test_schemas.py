
import pytest
from pydantic import ValidationError

from kg_rag.schemas import (
    AssertionStatus,
    ChunkExtraction,
    ExtractedEntity,
    ExtractedEntityType,
    ExtractedRelationship,
    GraphEntityType,
    RelationshipType,
)


def test_valid_product_entity():
    entity = ExtractedEntity(
        entity_type=ExtractedEntityType.PRODUCT,
        name="Microsoft Azure",
        normalized_name="microsoft azure",
        category="Cloud platform",
        evidence_quote="Microsoft Azure is a cloud platform.",
        confidence=0.98,
        assertion_status=AssertionStatus.EXPLICIT,
    )

    assert entity.name == "Microsoft Azure"
    assert entity.entity_type == ExtractedEntityType.PRODUCT


def test_financial_metric_requires_value_and_period():
    with pytest.raises(ValidationError):
        ExtractedEntity(
            entity_type=ExtractedEntityType.FINANCIAL_METRIC,
            name="Revenue",
            normalized_name="revenue",
            evidence_quote="Revenue increased during the year.",
            confidence=0.95,
            assertion_status=AssertionStatus.EXPLICIT,
        )


def test_financial_metric_accepts_reported_value():
    entity = ExtractedEntity(
        entity_type=ExtractedEntityType.FINANCIAL_METRIC,
        name="Revenue",
        normalized_name="revenue",
        value="$245.1 billion",
        currency="USD",
        period="FY2026",
        evidence_quote="Revenue was $245.1 billion in FY2026.",
        confidence=0.99,
        assertion_status=AssertionStatus.EXPLICIT,
    )

    assert entity.value == "$245.1 billion"


def test_confidence_must_be_between_zero_and_one():
    with pytest.raises(ValidationError):
        ExtractedEntity(
            entity_type=ExtractedEntityType.PRODUCT,
            name="Azure",
            normalized_name="azure",
            evidence_quote="Azure is a Microsoft product.",
            confidence=1.5,
            assertion_status=AssertionStatus.EXPLICIT,
        )


def test_valid_company_product_relationship():
    relationship = ExtractedRelationship(
        relationship_type=RelationshipType.OFFERS_PRODUCT,
        source_entity_name="Microsoft",
        source_entity_type=GraphEntityType.COMPANY,
        target_entity_name="Azure",
        target_entity_type=GraphEntityType.PRODUCT,
        evidence_quote="Microsoft offers Azure cloud services.",
        confidence=0.98,
        assertion_status=AssertionStatus.EXPLICIT,
    )

    assert relationship.relationship_type == (
        RelationshipType.OFFERS_PRODUCT
    )


def test_invalid_relationship_endpoints_are_rejected():
    with pytest.raises(ValidationError):
        ExtractedRelationship(
            relationship_type=RelationshipType.OFFERS_PRODUCT,
            source_entity_name="Azure",
            source_entity_type=GraphEntityType.PRODUCT,
            target_entity_name="Microsoft",
            target_entity_type=GraphEntityType.COMPANY,
            evidence_quote="Microsoft offers Azure cloud services.",
            confidence=0.98,
            assertion_status=AssertionStatus.EXPLICIT,
        )


def test_chunk_extraction_accepts_empty_results():
    extraction = ChunkExtraction(
        entities=[],
        relationships=[],
    )

    assert extraction.entities == []
    assert extraction.relationships == []
