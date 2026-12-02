import asyncio
import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.repositories.catalog import find_dataset
from app.db.session import create_mysql_engine
from app.rag.collections import (
    IndexNotReady,
    ProductIndexRecord,
    ProductVector,
    ProductVectorIndex,
    product_vector_id,
)
from app.rag.embeddings import DENSE_DIMENSION, EmbeddingPair
from app.rag.filters import ProductFilters
from app.rag.hybrid_retriever import search_product_vectors
from app.rag.milvus_client import milvus_connection
from app.services.product_search import index_product_snapshot, search_product_snapshot
from pipelines.import_catalog import FIXTURE_PATH, load_bundle, run_import

FIXTURE = Path(__file__).with_name("fixtures") / "synthetic_product_vectors.json"


def _embedding(prefix: Sequence[float], sparse: dict[int, float]) -> EmbeddingPair:
    return EmbeddingPair(tuple(prefix) + (0.0,) * (DENSE_DIMENSION - len(prefix)), sparse)


@contextmanager
def temporary_index(embedding_version: str) -> Iterator[ProductVectorIndex]:
    # Only this run's generated collection is eligible for test cleanup.
    settings = Settings(
        milvus_collection_prefix=f"fixture_w3_{uuid4().hex}",
        retrieval_channel_topk=2,
        retrieval_fused_topk=3,
    )
    with milvus_connection(settings, timeout=15) as client:
        index = ProductVectorIndex(client, settings, embedding_version)
        try:
            yield index
        finally:
            if client.has_collection(index.name, timeout=15):
                client.drop_collection(index.name, timeout=15)


@pytest.mark.integration
def test_real_milvus_channel_recall_rrf_and_filters() -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    version = payload["dataset_version"]
    other_version = f"{version}-other"
    category = payload["category"]
    expected = payload["expected"]

    def from_fixture(row: dict) -> EmbeddingPair:
        return _embedding(
            row["dense_prefix"], {int(key): value for key, value in row["sparse"].items()}
        )

    products = [
        ProductVector(
            ProductIndexRecord(
                product_id=row["id"],
                dataset_version=version if row["group"] == "current" else other_version,
                category=category if row["category"] == "filter" else row["category"],
                marketplace=row["marketplace"],
                currency=row["currency"],
                price_minor=row["price_minor"],
                rating_x10=-1,
                observed_ts=0,
                content_preview=f"Synthetic product {row['id']}",
            ),
            from_fixture(row),
        )
        for row in payload["products"]
    ]
    query = from_fixture(payload["query"])
    base = ProductFilters(dataset_version=version)
    constrained = ProductFilters(
        dataset_version=version,
        category=category,
        marketplace="US",
        currency="USD",
        min_price_minor=0,
        max_price_minor=5000,
    )

    with temporary_index(payload["embedding_version"]) as index:
        index.ensure()
        index.upsert(products)
        index.upsert(products)
        index.client.flush(index.name, timeout=60)
        index.verify_coverage(version, 5)
        index.verify_coverage(other_version, 1)
        dense = search_product_vectors(index, query, base, "dense")
        sparse = search_product_vectors(index, query, base, "sparse")
        fused = search_product_vectors(index, query, base)
        assert [hit.product_id for hit in dense] == expected["dense"]
        assert [hit.product_id for hit in sparse] == expected["sparse"]
        assert fused[0].product_id == expected["rrf_top"]
        assert fused[0].score == pytest.approx(2 / 62)
        assert {hit.product_id for hit in fused} == {1, 2, 3}
        for mode in ("dense", "sparse", "hybrid"):
            assert [
                hit.product_id for hit in search_product_vectors(index, query, constrained, mode)
            ] == expected["filtered"]

        # Removing one fixture vector exposes partial coverage. Upserting the snapshot repairs it.
        index.client.delete(
            index.name,
            ids=[product_vector_id(version, index.embedding_version, 3)],
            timeout=15,
        )
        with pytest.raises(IndexNotReady):
            index.verify_coverage(version, 5)
        assert search_product_vectors(index, query, constrained) == []
        index.upsert(products)
        index.verify_coverage(version, 5)
        assert [hit.product_id for hit in search_product_vectors(index, query, constrained)] == [3]

        changed = products[2].record.model_copy(update={"price_minor": 6000})
        index.upsert([replace(products[2], record=changed)])
        assert search_product_vectors(index, query, constrained) == []

    with temporary_index(payload["embedding_version"]) as rebuilt:
        rebuilt.ensure()
        rebuilt.upsert(products)
        assert [hit.product_id for hit in search_product_vectors(rebuilt, query, constrained)] == [
            3
        ]

    print(
        "Real Milvus, hand-authored vectors: dense [1, 3], sparse [2, 3], RRF top 3, filtered [3]"
    )


class SyntheticCatalogEmbedder:
    version = "synthetic-w3-mysql-roundtrip-v1"

    def encode(self, texts: Sequence[str]) -> list[EmbeddingPair]:
        return [
            _embedding([1.0, 0.0], {7: 1.0})
            if text.startswith("宠物梳")
            else _embedding([0.0, 1.0], {8: 1.0})
            for text in texts
        ]


@pytest.mark.integration
def test_catalog_to_milvus_to_mysql_round_trip() -> None:
    embedder = SyntheticCatalogEmbedder()
    bundle, checksum = load_bundle(FIXTURE_PATH)
    version = bundle.dataset.version

    async def round_trip(index: ProductVectorIndex) -> None:
        await run_import(bundle, checksum)
        engine = create_mysql_engine(Settings())
        try:
            async with AsyncSession(engine) as session:
                dataset = await find_dataset(session, version)
                assert dataset is not None
                assert await index_product_snapshot(session, dataset, index, embedder) == 3
                hits = await search_product_snapshot(
                    session,
                    dataset,
                    index,
                    embedder,
                    ProductFilters(dataset_version=version, category="清洁与护理"),
                    "宠物梳",
                    "hybrid",
                )
                assert [item["product"]["title"] for item in hits] == ["宠物梳 · 样例"]
                assert hits[0]["product"]["price"] is None
        finally:
            await engine.dispose()

    with temporary_index(embedder.version) as index:
        asyncio.run(round_trip(index))
    print(
        "Real MySQL -> Milvus -> MySQL: indexed 3 synthetic products and hydrated the filtered hit"
    )
