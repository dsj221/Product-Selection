import asyncio
from pathlib import Path

import pytest

from app.algorithms.absa import ReviewEvidenceError
from app.config import Settings
from evaluation.absa_metrics import MatchCounts, score_extraction, score_sentiment
from evaluation.review_absa import (
    FIXTURE,
    REPLAY,
    Replay,
    evaluate,
    load_benchmark,
    make_replay_transport,
    verify_reviewed_benchmark,
)


def test_absa_fixture_replay_measures_errors_and_latency() -> None:
    benchmark, _ = load_benchmark(FIXTURE)
    replay = Replay.model_validate_json(REPLAY.read_bytes())
    transport = make_replay_transport(benchmark, replay)
    settings = Settings(
        _env_file=None,
        llm_provider="openai_compatible",
        llm_base_url="http://127.0.0.1",
        llm_api_key="",
        llm_model="synthetic-replay",
    )
    result = asyncio.run(evaluate(benchmark, settings, transport))
    assert result["review_count"] == 8
    assert result["accepted_reviews"] == 6
    assert result["extraction_counts"] == {"tp": 7, "fp": 2, "fn": 5}
    assert result["extraction_micro_f1"] == pytest.approx(2 / 3)
    assert result["sentiment_macro_f1"] == pytest.approx(0.575)
    assert result["evidence"] == {
        "passed": 10,
        "attempted": 11,
        "pass_rate": pytest.approx(10 / 11),
    }
    assert result["latency_ms"]["samples"] == 8
    assert 0 <= result["latency_ms"]["p50"] <= result["latency_ms"]["p95"]
    assert result["error_counts"] == {
        "SENTIMENT_DISAGREEMENT": 1,
        "EVIDENCE_MISMATCH": 1,
        "LLM_REFUSED": 1,
        "ASPECT_OR_SPAN_DISAGREEMENT": 3,
    }
    errors = {case["case_id"]: case for case in result["error_examples"]}
    assert errors["chinese-emoji"]["evidence_passed"] == 1
    assert errors["chinese-emoji"]["extraction"] == {"tp": 0, "fp": 0, "fn": 2}
    assert errors["chinese-emoji"]["evidence_errors"][0]["aspect_index"] == 1
    assert errors["repeat-exact-phrase"]["extraction"]["fp"] == 1
    assert "review" not in errors["chinese-emoji"]


def test_live_requires_review_record_and_held_out_product_groups() -> None:
    benchmark, _ = load_benchmark(FIXTURE)
    with pytest.raises(ValueError, match="human review record"):
        verify_reviewed_benchmark(benchmark)
    reviewed = benchmark.model_copy(update={"human_reviewed": True, "review_record": "test-audit"})
    with pytest.raises(ValueError, match="product groups"):
        verify_reviewed_benchmark(reviewed)
    reviewed.cases = [
        case.model_copy(update={"product_group": f"test-product-{index}"})
        for index, case in enumerate(reviewed.cases)
    ]
    verify_reviewed_benchmark(reviewed)


def test_absent_labels_are_undefined_and_repeated_spans_do_not_inflate_recall() -> None:
    benchmark, _ = load_benchmark(FIXTURE)
    aspect = benchmark.cases[0].expected.aspects[0]
    assert MatchCounts().f1 is None
    assert score_extraction([aspect], [aspect, aspect]) == MatchCounts(1, 1, 0)
    assert score_extraction([aspect], []) == MatchCounts(0, 0, 1)
    other = aspect.model_copy(update={"sentiment": "negative"})
    sentiments = score_sentiment([aspect], [other])
    assert sentiments["positive"] == MatchCounts(0, 0, 1)
    assert sentiments["negative"] == MatchCounts(0, 1, 0)
    assert sentiments["neutral"].f1 is None


def test_evaluation_rejects_gold_with_shifted_evidence(tmp_path: Path) -> None:
    original = FIXTURE.read_text(encoding="utf-8")
    changed = tmp_path / "changed.json"
    changed.write_text(original.replace('"start": 2,', '"start": 3,', 1), encoding="utf-8")
    with pytest.raises(ReviewEvidenceError, match="EVIDENCE_MISMATCH"):
        load_benchmark(changed)
