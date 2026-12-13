
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ExtractedEntityType(str, Enum):
    BUSINESS_SEGMENT = "business_segment"
    PRODUCT = "product"
    RISK = "risk"
    FINANCIAL_METRIC = "financial_metric"
    ORGANIZATION = "organization"


class AssertionStatus(str, Enum):
    EXPLICIT = "explicit"
    INFERRED = "inferred"


class ExtractedEntity(BaseModel):
    """A domain entity extracted from an SEC filing chunk."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    entity_type: ExtractedEntityType

    name: str = Field(min_length=1, max_length=300)
    normalized_name: str = Field(min_length=1, max_length=300)

    description: str | None = None
    category: str | None = None
    organization_type: str | None = None

    # Financial metric attributes.
    value: str | None = None
    unit: str | None = None
    currency: str | None = None
    period: str | None = None
    metric_context: str | None = None

    evidence_quote: str = Field(min_length=5)
    confidence: float = Field(ge=0.0, le=1.0)
    assertion_status: AssertionStatus

    @model_validator(mode="after")
    def validate_entity_attributes(self):
        if self.entity_type == ExtractedEntityType.FINANCIAL_METRIC:
            if self.value is None:
                raise ValueError(
                    "Financial metrics must include a reported value."
                )

            if self.period is None:
                raise ValueError(
                    "Financial metrics must include a reporting period."
                )

        return self
