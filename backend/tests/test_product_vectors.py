import asyncio
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.db.models import Product
from app.rag.collections import product_vector_id
from app.rag.embeddings import DENSE_DIMENSION, BgeM3Embedder, EmbeddingPair, EmbeddingUnavailable
from app.rag.filters import ProductFilters, minor_units
from app.rag.hybrid_retriever import ProductHit
from app.services.product_search import hydrate_hits


def test_filter_values_are_passed_as_parameters() -> None:
    category = '喂食器 "静音" \\ 样例'
    filters = ProductFilters(
        dataset_version="fixture-v1",
        category=category,
        marketplace="US",
        currency="USD",
        min_price_minor=0,
        max_price_minor=6000,
    )
    expression, params = filters.expression("fixture-vector-v1")
    assert category not in expression
    assert "{category}" in expression
    assert "price_minor >= 0" in expression
    assert params == {
        "dataset_version": "fixture-v1",
        "embedding_version": "fixture-vector-v1",
        "category": category,
        "marketplace": "US",
        "currency": "USD",
        "min_price_minor": 0,
        "max_price_minor": 6000,
    }


@pytest.mark.parametrize(
    "bad",
    [
        {"max_price_minor": 5000},
        {"currency": "USD", "min_price_minor": "10"},
        {"currency": "USD", "min_price_minor": 10, "max_price_minor": 9},
        {"category": "宠" * 86},
        {"currency": "ZZZ"},
        {"unexpected": True},
    ],
)
def test_filter_rejects_untyped_or_unsafe_values(bad: dict) -> None:
    with pytest.raises(ValidationError):
        ProductFilters(dataset_version="fixture-v1", **bad)


def test_prices_use_currency_units_and_preserve_unknown() -> None:
    assert minor_units(Decimal("39.95"), "USD") == 3995
    assert minor_units(Decimal("5000.00"), "JPY") == 5000
    assert minor_units(Decimal("3.45"), "KWD") == 3450
    assert minor_units(Decimal("10.01"), "JPY") == -1
    assert minor_units(None, "USD") == minor_units(Decimal("0"), None) == -1
    assert minor_units(Decimal("0"), "USD") == 0


def test_stable_id_is_scoped_to_snapshot_and_embedding() -> None:
    source = product_vector_id("dataset-v1", "embedding-v1", 42)
    assert source == product_vector_id("dataset-v1", "embedding-v1", 42)
    assert (
        len(
            {
                source,
                product_vector_id("dataset-v2", "embedding-v1", 42),
                product_vector_id("dataset-v1", "embedding-v2", 42),
                product_vector_id("dataset-v1", "embedding-v1", 43),
            }
        )
        == 4
    )


class FakeFlagModel:
    def encode(self, sentences: list[str], **options: object) -> dict:
        assert options["return_dense"] is True and options["return_sparse"] is True
        assert options["return_colbert_vecs"] is False
        return {
            "dense_vecs": [[1.0] + [0.0] * (DENSE_DIMENSION - 1) for _ in sentences],
            "lexical_weights": [{"7": 0.25, "8": 0.0} for _ in sentences],
        }


def test_bge_adapter_converts_learned_token_weights() -> None:
    embedder = BgeM3Embedder(Settings(_env_file=None), model=FakeFlagModel())
    (pair,) = embedder.encode(["自动喂食器"])
    assert len(pair.dense) == 1024
    assert pair.sparse == {7: 0.25}
    assert "bge-m3" in embedder.version


def test_numeric_fixture_weights_are_normalized_for_pymilvus() -> None:
    pair = EmbeddingPair((1,) + (0,) * (DENSE_DIMENSION - 1), {7: 2})
    assert type(pair.dense[0]) is float
    assert pair.sparse == {7: 2.0}
    assert type(pair.sparse[7]) is float


def test_bge_adapter_rejects_empty_sparse_output() -> None:
    class MissingWeights(FakeFlagModel):
        def encode(self, sentences: list[str], **options: object) -> dict:
            return {**super().encode(sentences, **options), "lexical_weights": [{}]}

    embedder = BgeM3Embedder(Settings(_env_file=None), model=MissingWeights())
    with pytest.raises(EmbeddingUnavailable):
        embedder.encode(["自动喂食器"])


def test_rerank_uses_mysql_text_and_filters_before_scoring(monkeypatch: pytest.MonkeyPatch) -> None:
    def product(product_id: int, marketplace: str) -> Product:
        return Product(
            id=product_id,
            dataset_id=4,
            title=f"Fixture {product_id}",
            description=f"Authoritative description {product_id}",
            platform="fixture",
            marketplace=marketplace,
        )

    async def fetch_products(session, dataset_id, product_ids, *, include_description):
        assert dataset_id == 4 and product_ids == [6, 1, 2, 3, 4]
        assert include_description
        return {1: product(1, "CA"), **{key: product(key, "US") for key in (2, 3, 4)}}

    class Score:
        def score(self, query: str, passages: list[str]) -> list[float]:
            assert query == "slow feeder"
            assert passages == [
                f"Fixture {key}\nAuthoritative description {key}" for key in (2, 3, 4)
            ]
            return [0.5, 0.5, -0.7]

    monkeypatch.setattr("app.db.repositories.catalog.products_by_id", fetch_products)
    items = asyncio.run(
        hydrate_hits(
            None,
            4,
            [ProductHit(key, 1.0) for key in (6, 1, 2, 3, 4)],
            ProductFilters(dataset_version="fixture-v1", marketplace="US"),
            query="slow feeder",
            reranker=Score(),
            min_score=0,
            top_k=3,
        )
    )
    assert [(item["product"]["id"], item["score"]) for item in items] == [("2", 0.5), ("3", 0.5)]
