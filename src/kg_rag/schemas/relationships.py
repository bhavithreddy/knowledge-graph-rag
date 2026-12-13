
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from kg_rag.schemas.entities import AssertionStatus


class GraphEntityType(str, Enum):
    COMPANY = "company"
    BUSINESS_SEGMENT = "business_segment"
    PRODUCT = "product"
    RISK = "risk"
    FINANCIAL_METRIC = "financial_metric"
    ORGANIZATION = "organization"


class RelationshipType(str, Enum):
    HAS_SEGMENT = "HAS_SEGMENT"
    OFFERS_PRODUCT = "OFFERS_PRODUCT"
    HAS_RISK = "HAS_RISK"
    REPORTED_METRIC = "REPORTED_METRIC"
    SUPPLIES_TO = "SUPPLIES_TO"
    CUSTOMER_OF = "CUSTOMER_OF"
    BELONGS_TO = "BELONGS_TO"


class ExtractedRelationship(BaseModel):
    """A source-grounded relationship extracted from a filing."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    relationship_type: RelationshipType

    source_entity_name: str = Field(min_length=1, max_length=300)
    source_entity_type: GraphEntityType

    target_entity_name: str = Field(min_length=1, max_length=300)
    target_entity_type: GraphEntityType

    evidence_quote: str = Field(min_length=5)
    confidence: float = Field(ge=0.0, le=1.0)
    assertion_status: AssertionStatus

    @model_validator(mode="after")
    def validate_relationship_endpoints(self):
        expected = {
            RelationshipType.HAS_SEGMENT: (
                GraphEntityType.COMPANY,
                GraphEntityType.BUSINESS_SEGMENT,
            ),
            RelationshipType.OFFERS_PRODUCT: (
                GraphEntityType.COMPANY,
                GraphEntityType.PRODUCT,
            ),
            RelationshipType.HAS_RISK: (
                GraphEntityType.COMPANY,
                GraphEntityType.RISK,
            ),
            RelationshipType.REPORTED_METRIC: (
                GraphEntityType.COMPANY,
                GraphEntityType.FINANCIAL_METRIC,
            ),
            RelationshipType.SUPPLIES_TO: (
                GraphEntityType.ORGANIZATION,
                GraphEntityType.COMPANY,
            ),
            RelationshipType.CUSTOMER_OF: (
                GraphEntityType.ORGANIZATION,
                GraphEntityType.COMPANY,
            ),
            RelationshipType.BELONGS_TO: (
                GraphEntityType.PRODUCT,
                GraphEntityType.BUSINESS_SEGMENT,
            ),
        }

        expected_source, expected_target = expected[
            self.relationship_type
        ]

        if self.source_entity_type != expected_source:
            raise ValueError(
                f"{self.relationship_type.value} requires source "
                f"type {expected_source.value}."
            )

        if self.target_entity_type != expected_target:
            raise ValueError(
                f"{self.relationship_type.value} requires target "
                f"type {expected_target.value}."
            )

        return self
