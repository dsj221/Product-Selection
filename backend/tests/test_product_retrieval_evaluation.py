import json
from math import log2
from pathlib import Path

import pytest

from evaluation.product_retrieval import CATALOG, QRELS, load_benchmark
from evaluation.ranking import KeywordBaseline, macro_average, score_ranking


def test_rank_metrics_count_graded_hits_and_full_depth_mrr() -> None:
    grades = {"strong": 2, "partial": 1}
    first = score_ranking(["irrelevant", "partial"], grades)
    assert first.recall_at_10 == 0.5
    assert first.ndcg_at_10 == pytest.approx((1 / log2(3)) / (3 + 1 / log2(3)))
    assert first.mrr == 0.5

    late = score_ranking([str(rank) for rank in range(10)] + ["strong"], grades)
    assert late.recall_at_10 == late.ndcg_at_10 == 0.0
    assert late.mrr == pytest.approx(1 / 11)
    assert macro_average([first, late]).recall_at_10 == 0.25
    assert score_ranking([], grades).mrr == 0.0
    with pytest.raises(ValueError, match="duplicate"):
        score_ranking(["strong", "strong"], grades)


def test_keyword_baseline_orders_ties_and_skips_nonmatches() -> None:
    baseline = KeywordBaseline(
        {"B": "Kibble for dogs", "A": "kibble for dogs", "C": "长毛猫开结梳"}
    )
    assert [hit.product_id for hit in baseline.search("KIBBLE", 10)] == ["A", "B"]
    assert [hit.product_id for hit in baseline.search("长毛猫", 10)] == ["C"]
    assert baseline.search("travel crate", 10) == []


def test_benchmark_rejects_different_catalog_content(tmp_path: Path) -> None:
    benchmark, bundle, _ = load_benchmark()
    assert len(bundle.products) == 25 and len(benchmark.queries) == 10
    changed = tmp_path / "catalog.json"
    changed.write_bytes(CATALOG.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="provenance"):
        load_benchmark(catalog_path=changed)


def test_benchmark_rejects_out_of_pool_judgments(tmp_path: Path) -> None:
    payload = json.loads(QRELS.read_bytes())
    payload["queries"][0]["grades"]["outside-pool"] = 2
    changed = tmp_path / "qrels.json"
    changed.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid candidates"):
        load_benchmark(qrels_path=changed)
