from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


def _nonblank(value: str) -> str:
    if not value.strip():
        raise ValueError("Text must contain at least one non-whitespace character")
    return value


AspectLabel = Annotated[str, Field(strict=True, min_length=1), AfterValidator(_nonblank)]
Sentiment = Literal["positive", "neutral", "negative", "unknown"]


class ReviewAspect(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    aspect: AspectLabel | None = Field(description="Surface aspect label, or null if implicit")
    normalized_aspect: AspectLabel = Field(description="Canonical aspect label, or 'unknown'")
    sentiment: Sentiment
    evidence: Annotated[str, Field(strict=True, min_length=1), AfterValidator(_nonblank)]
    start: int = Field(strict=True, ge=0, description="Inclusive Python Unicode code-point offset")
    end: int = Field(strict=True, ge=1, description="Exclusive Python Unicode code-point offset")
    severity: int | None = Field(default=None, strict=True, ge=1, le=5)

    @model_validator(mode="after")
    def validate_span_and_severity(self) -> Self:
        if self.end <= self.start:
            raise ValueError("Evidence end must be greater than start")
        if self.severity is not None and self.sentiment != "negative":
            raise ValueError("Severity is only applicable to negative sentiment")
        return self


class ReviewAbsaOutput(BaseModel):
    """Structured aspects for one review, with an empty list when none are identified."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    aspects: tuple[ReviewAspect, ...]
