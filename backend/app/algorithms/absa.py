from typing import Literal

from app.schemas.absa import ReviewAbsaOutput, ReviewAspect

EvidenceErrorCode = Literal["SPAN_OUT_OF_BOUNDS", "EVIDENCE_MISMATCH"]


class ReviewEvidenceError(ValueError):
    """A structured aspect does not match its original review span."""

    def __init__(self, code: EvidenceErrorCode, aspect_index: int, start: int, end: int) -> None:
        self.code = code
        self.aspect_index = aspect_index
        self.start = start
        self.end = end
        super().__init__(f"{code}: aspects[{aspect_index}] at [{start}, {end})")


def validate_review_evidence(original: str, aspect: ReviewAspect, index: int) -> None:
    start, end = aspect.start, aspect.end
    if end > len(original):
        raise ReviewEvidenceError("SPAN_OUT_OF_BOUNDS", index, start, end)
    if original[start:end] != aspect.evidence:
        raise ReviewEvidenceError("EVIDENCE_MISMATCH", index, start, end)


def validate_review_absa(original: str, payload: object) -> ReviewAbsaOutput:
    """Validate one output against the raw review using exact Python str slicing."""
    output = ReviewAbsaOutput.model_validate(payload)
    for index, aspect in enumerate(output.aspects):
        validate_review_evidence(original, aspect, index)
    return output
