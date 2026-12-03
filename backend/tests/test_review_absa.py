import json
from collections import Counter
from pathlib import Path
from unicodedata import normalize

import pytest
from pydantic import ValidationError

from app.algorithms.absa import ReviewEvidenceError, validate_review_absa
from app.schemas.absa import ReviewAbsaOutput

FIXTURE = Path(__file__).parents[1] / "evaluation" / "fixtures" / "review_absa_synthetic_v1.json"
CORPUS = json.loads(FIXTURE.read_text(encoding="utf-8"))
CASES = {case["id"]: case for case in CORPUS["cases"]}
QUIET = CASES["repeat-exact-phrase"]["expected"]["aspects"][0]


@pytest.mark.parametrize("case", CASES.values(), ids=CASES.keys())
def test_synthetic_review_annotations_round_trip(case: dict) -> None:
    result = validate_review_absa(case["review"], case["expected"])
    assert result.model_dump(mode="json") == case["expected"]
    for aspect in result.aspects:
        assert case["review"][aspect.start : aspect.end] == aspect.evidence


def test_fixture_is_labeled_and_covers_each_sentiment() -> None:
    assert CORPUS["fixture_version"] == "w4-absa-synthetic-v1"
    assert CORPUS["source_kind"] == "synthetic"
    assert len(CASES) == len(CORPUS["cases"]) == 8
    assert Counter(
        row["sentiment"] for case in CASES.values() for row in case["expected"]["aspects"]
    ) == {"positive": 5, "neutral": 2, "negative": 4, "unknown": 1}
    assert CASES["implicit-attribute"]["expected"]["aspects"][0]["aspect"] is None
    assert CASES["implicit-attribute"]["expected"]["aspects"][0]["severity"] is None


@pytest.mark.parametrize(
    "changes",
    [
        {"sentiment": "mixed"},
        {"normalized_aspect": " "},
        {"evidence": "\r\n "},
        {"start": -1},
        {"start": True},
        {"end": "6"},
        {"start": 6},
        {"start": 7},
        {"severity": 2},
        {"sentiment": "negative", "severity": 0},
        {"sentiment": "negative", "severity": 6},
        {"sentiment": "negative", "severity": "3"},
        {"confidence": 0.9},
    ],
)
def test_invalid_aspect_is_rejected(changes: dict) -> None:
    with pytest.raises(ValidationError):
        validate_review_absa("Quiet.", {"aspects": [{**QUIET, **changes}]})


def test_output_schema_accepts_structured_empty_list_and_forbids_extra_fields() -> None:
    assert ReviewAbsaOutput.model_json_schema()["properties"]["aspects"]["type"] == "array"
    assert validate_review_absa("No product attributes.", {"aspects": []}).aspects == ()
    with pytest.raises(ValidationError):
        validate_review_absa("Quiet.", {"aspects": [QUIET], "notes": "unsupported"})


def test_end_beyond_source_is_rejected_even_if_python_slice_would_match() -> None:
    with pytest.raises(ReviewEvidenceError) as exc:
        validate_review_absa("Quiet.", {"aspects": [{**QUIET, "end": 7}]})
    assert (exc.value.code, exc.value.aspect_index, exc.value.start, exc.value.end) == (
        "SPAN_OUT_OF_BOUNDS",
        0,
        0,
        7,
    )


def test_existing_excerpt_at_wrong_offset_is_rejected_without_echoing_text() -> None:
    case = CASES["repeat-exact-phrase"]
    second = {**case["expected"]["aspects"][1], "start": 32, "end": 38}
    with pytest.raises(ReviewEvidenceError) as exc:
        validate_review_absa(case["review"], {"aspects": [QUIET, second]})
    assert (exc.value.code, exc.value.aspect_index) == ("EVIDENCE_MISMATCH", 1)
    assert "Quiet." not in str(exc.value)


@pytest.mark.parametrize("encoding,code_unit_bytes", [("utf-8", 1), ("utf-16-le", 2)])
def test_offsets_in_other_units_are_rejected(encoding: str, code_unit_bytes: int) -> None:
    case = CASES["chinese-emoji"]
    text = case["review"] + " A long suffix ensures these offsets remain in range."
    aspect = case["expected"]["aspects"][0]
    start = len(text[: aspect["start"]].encode(encoding)) // code_unit_bytes
    end = len(text[: aspect["end"]].encode(encoding)) // code_unit_bytes
    with pytest.raises(ReviewEvidenceError, match="EVIDENCE_MISMATCH"):
        validate_review_absa(text, {"aspects": [{**aspect, "start": start, "end": end}]})


@pytest.mark.parametrize(
    "case_id,transform",
    [
        ("english-mixed", str.strip),
        ("combining-accent", lambda text: normalize("NFC", text)),
        ("crlf-and-unknown", lambda text: text.replace("\r\n", "\n")),
    ],
)
def test_transformed_text_is_not_used_as_original(case_id: str, transform) -> None:
    case = CASES[case_id]
    with pytest.raises(ReviewEvidenceError, match="EVIDENCE_MISMATCH"):
        validate_review_absa(transform(case["review"]), case["expected"])
