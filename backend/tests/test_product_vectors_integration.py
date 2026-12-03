import asyncio
import json
import sys
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import replace
from hashlib import file_digest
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
from app.rag.embeddings import (
    BGE_MODEL,
    BGE_REVISION,
    BGE_SNAPSHOT_FILES,
    DENSE_DIMENSION,
    BgeM3Embedder,
    EmbeddingPair,
)
from app.rag.filters import ProductFilters
from app.rag.hybrid_retriever import SearchMode, search_product_vectors
from app.rag.milvus_client import milvus_connection
from app.rag.reranker import (
    RERANKER_MODEL,
    RERANKER_REVISION,
    RERANKER_SNAPSHOT_FILES,
    BgeReranker,
    RerankerUnavailable,
)
from app.schemas.catalog import DatasetProvenance
from app.services.product_search import (
    hydrate_hits,
    index_product_snapshot,
    search_product_snapshot,
)
from pipelines import product_vectors
from pipelines.import_catalog import FIXTURE_PATH, load_bundle, run_import

FIXTURE = Path(__file__).with_name("fixtures") / "synthetic_product_vectors.json"
FEEDER_QUERY = "慢食喂食器"
BGE_WEIGHT_DIGESTS = {
    "pytorch_model.bin": "b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38",
    "sparse_linear.pt": "45c93804d2142b8f6d7ec6914ae23a1eee9c6a1d27d83d908a20d2afb3595ad9",
    "colbert_linear.pt": "19bfbae397c2b7524158c919d0e9b19393c5639d098f0a66932c91ed8f5f9abb",
}


def _embedding(prefix: Sequence[float], sparse: dict[int, float]) -> EmbeddingPair:
    return EmbeddingPair(tuple(prefix) + (0.0,) * (DENSE_DIMENSION - len(prefix)), sparse)


@contextmanager
def temporary_index(
    embedding_version: str, *, channel_topk: int = 2, final_topk: int = 10
) -> Iterator[ProductVectorIndex]:
    # Only this run's generated collection is eligible for test cleanup.
    settings = Settings(
        milvus_collection_prefix=f"fixture_w3_{uuid4().hex}",
        retrieval_channel_topk=channel_topk,
        retrieval_fused_topk=3,
        retrieval_final_topk=final_topk,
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


@pytest.mark.integration
@pytest.mark.model_weights
def test_bge_cpu_encoding() -> None:
    import torch
    from huggingface_hub import snapshot_download

    bundle, _ = load_bundle(FIXTURE_PATH)
    assert bundle.dataset.source_kind == "synthetic"
    embedder = BgeM3Embedder(Settings())
    pairs = embedder.encode([*(product.title for product in bundle.products), FEEDER_QUERY])
    snapshot = Path(
        snapshot_download(
            BGE_MODEL,
            revision=BGE_REVISION,
            allow_patterns=list(BGE_SNAPSHOT_FILES),
            local_files_only=True,
        )
    )
    for filename, expected in BGE_WEIGHT_DIGESTS.items():
        with (snapshot / filename).open("rb") as weights:
            assert file_digest(weights, "sha256").hexdigest() == expected, filename
    assert embedder.model is not None
    parameters = list(embedder.model.model.parameters())
    assert parameters and all(param.device.type == "cpu" for param in parameters)
    assert all(param.dtype == torch.float32 for param in parameters)
    for pair in pairs:
        assert len(pair.dense) == DENSE_DIMENSION
        assert sum(value**2 for value in pair.dense) == pytest.approx(1.0)
        assert pair.sparse
    assert len({pair.dense for pair in pairs}) == len(pairs)
    assert len({frozenset(pair.sparse.items()) for pair in pairs}) == len(pairs)
    print(
        f"BGE-M3 CPU/FP32: {embedder.version}, torch={torch.__version__}, "
        f"{len(pairs)} x {DENSE_DIMENSION} dense, sparse terms "
        f"{[len(pair.sparse) for pair in pairs]}, SHA-256 verified for all three weight files"
    )


@pytest.mark.integration
@pytest.mark.model_weights
def test_bge_product_retrieval() -> None:
    embedder = BgeM3Embedder(Settings())
    bundle, checksum = load_bundle(FIXTURE_PATH)
    version = bundle.dataset.version
    base = ProductFilters(dataset_version=version)
    us_feeders = ProductFilters(
        dataset_version=version,
        category="喂食与饮水",
        marketplace="US",
        currency="USD",
        min_price_minor=3995,
        max_price_minor=3995,
    )
    above_budget = us_feeders.model_copy(update={"min_price_minor": 0, "max_price_minor": 3994})
    ca_feeders = ProductFilters(
        dataset_version=version, category="喂食与饮水", marketplace="CA", currency="CAD"
    )
    unknown_price = ca_feeders.model_copy(update={"max_price_minor": 5000})
    modes: tuple[SearchMode, ...] = ("dense", "sparse", "hybrid")

    async def run(index: ProductVectorIndex) -> None:
        await run_import(bundle, checksum)
        engine = create_mysql_engine(Settings())
        try:
            async with AsyncSession(engine) as session:
                dataset = await find_dataset(session, version)
                assert dataset is not None
                assert DatasetProvenance.from_record(dataset).source_kind == "synthetic"
                assert await index_product_snapshot(session, dataset, index, embedder) == 3
                assert await index_product_snapshot(session, dataset, index, embedder) == 3
                (query,) = await asyncio.to_thread(embedder.encode, [FEEDER_QUERY])
                lists = {
                    mode: await asyncio.to_thread(search_product_vectors, index, query, base, mode)
                    for mode in modes
                }
                ranks: dict[int, float] = {}
                for mode in ("dense", "sparse"):
                    for rank, hit in enumerate(lists[mode], 1):
                        ranks[hit.product_id] = ranks.get(hit.product_id, 0) + 1 / (
                            index.settings.retrieval_rrf_k + rank
                        )
                fused = lists["hybrid"]
                assert {hit.product_id for hit in fused} == ranks.keys()
                assert [hit.score for hit in fused] == pytest.approx(
                    sorted(ranks.values(), reverse=True)
                )
                for hit in fused:
                    assert hit.score == pytest.approx(ranks[hit.product_id])

                for mode in modes:
                    matches = await hydrate_hits(session, dataset.id, lists[mode], base)
                    assert matches[0]["product"]["marketplace"] in {"US", "CA"}
                    assert matches[0]["product"]["category"] == "喂食与饮水"
                    eligible = await asyncio.to_thread(
                        search_product_vectors, index, query, us_feeders, mode
                    )
                    assert len(eligible) == 1
                    filtered = await hydrate_hits(session, dataset.id, eligible, us_feeders)
                    assert [item["product"]["title"] for item in filtered] == ["慢食喂食器 · 样例"]
                    assert filtered[0]["product"]["price"] == "39.95"
                    assert (
                        await asyncio.to_thread(
                            search_product_vectors, index, query, above_budget, mode
                        )
                        == []
                    )
                    assert (
                        len(
                            await asyncio.to_thread(
                                search_product_vectors, index, query, ca_feeders, mode
                            )
                        )
                        == 1
                    )
                    assert (
                        await asyncio.to_thread(
                            search_product_vectors, index, query, unknown_price, mode
                        )
                        == []
                    )
                    observed = [
                        f"{item['product']['title']} ({item['product']['marketplace']})"
                        for item in matches
                    ]
                    print(f"{mode}: {observed}; filtered: US/USD 3995; over budget/unknown: []")
        finally:
            await engine.dispose()

    with temporary_index(embedder.version) as index:
        asyncio.run(run(index))
    print(f"Real Milvus: indexed 3 synthetic products twice from {version}; RRF scores verified")


@pytest.mark.integration
@pytest.mark.model_weights
def test_bge_product_reranking(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    import torch
    from huggingface_hub import snapshot_download
    from huggingface_hub.errors import LocalEntryNotFoundError

    fixture = Path(__file__).with_name("fixtures") / "synthetic_reranker_catalog.json"
    bundle, checksum = load_bundle(fixture)
    assert bundle.dataset.source_kind == "synthetic"
    version = bundle.dataset.version
    query = "Which bowl has raised maze ridges that divide kibble into small pockets?"
    negation_query = "Which pet feeder slows down a dog that gulps dry kibble?"
    preferred_title = "Maze puzzle bowl · Synthetic"
    base = ProductFilters(dataset_version=version)
    us_exact_price = ProductFilters(
        dataset_version=version,
        category="Feeding",
        marketplace="US",
        currency="USD",
        min_price_minor=3995,
        max_price_minor=3995,
    )
    ca_unknown_price = ProductFilters(
        dataset_version=version,
        category="Feeding",
        marketplace="CA",
        currency="CAD",
        max_price_minor=5000,
    )

    with temporary_index(BgeM3Embedder(Settings()).version, channel_topk=3, final_topk=2) as index:
        embedder = BgeM3Embedder(index.settings)
        reranker = BgeReranker(index.settings)

        def unavailable_for_reranker(repo_id: str, **options) -> str:
            if repo_id == RERANKER_MODEL:
                raise LocalEntryNotFoundError("Test fixture simulates missing reranker weights")
            return snapshot_download(repo_id, **options)

        async def verify() -> tuple[list[dict], list[dict], list[dict]]:
            await run_import(bundle, checksum)
            engine = create_mysql_engine(index.settings)
            try:
                async with AsyncSession(engine) as session:
                    dataset = await find_dataset(session, version)
                    assert dataset is not None
                    assert await index_product_snapshot(session, dataset, index, embedder) == 3

                    async def search(
                        filters: ProductFilters, model: BgeReranker | None, question: str = query
                    ) -> list[dict]:
                        return await search_product_snapshot(
                            session,
                            dataset,
                            index,
                            embedder,
                            filters,
                            question,
                            "hybrid",
                            reranker=model,
                        )

                    raw = await search(base, None)
                    assert len(raw) == 3
                    ranked = await search(base, reranker)
                    assert len(ranked) == 2
                    assert ranked[0]["product"]["title"] == preferred_title
                    assert ranked[0]["score"] > ranked[1]["score"]
                    assert {row["product"]["id"] for row in ranked} <= {
                        row["product"]["id"] for row in raw
                    }

                    challenge = await search(base, reranker, negation_query)
                    assert len(challenge) == 2
                    assert challenge[0]["score"] >= challenge[1]["score"]

                    filtered = await search(us_exact_price, reranker)
                    assert [row["product"]["title"] for row in filtered] == [preferred_title]
                    assert filtered[0]["product"]["price"] == "39.95"
                    assert filtered[0]["product"]["marketplace"] == "US"

                    with monkeypatch.context() as patch:
                        patch.setattr("huggingface_hub.snapshot_download", unavailable_for_reranker)
                        missing = BgeReranker(index.settings)
                        assert await search(ca_unknown_price, missing) == []
                        too_expensive = us_exact_price.model_copy(
                            update={"min_price_minor": None, "max_price_minor": 2994}
                        )
                        assert await search(too_expensive, missing) == []
                        with pytest.raises(
                            RerankerUnavailable, match="model weights could not be loaded"
                        ):
                            await search(base, missing)
                    return raw, ranked, challenge
            finally:
                await engine.dispose()

        raw, ranked, challenge = asyncio.run(verify())
        snapshot = Path(
            snapshot_download(
                RERANKER_MODEL,
                revision=RERANKER_REVISION,
                allow_patterns=list(RERANKER_SNAPSHOT_FILES),
                local_files_only=True,
            )
        )
        with (snapshot / "model.safetensors").open("rb") as weights:
            assert file_digest(weights, "sha256").hexdigest() == (
                "d9e3e081faff1eefb84019509b2f5558fd74c1a05a2c7db22f74174fcedb5286"
            )
        model, _ = reranker._components
        parameters = list(model.parameters())
        assert parameters
        assert all(
            param.device.type == "cpu" and param.dtype == torch.float32 for param in parameters
        )

        argv = [
            "product_vectors",
            "search",
            "--dataset-version",
            version,
            "--query",
            query,
            "--mode",
            "rerank",
        ]
        capsys.readouterr()
        with monkeypatch.context() as patch:
            patch.setenv("MILVUS_COLLECTION_PREFIX", index.settings.milvus_collection_prefix)
            patch.setenv("RETRIEVAL_FINAL_TOPK", "2")
            patch.setattr(sys, "argv", argv)
            patch.setattr(product_vectors, "BgeM3Embedder", lambda _: embedder)
            patch.setattr(product_vectors, "BgeReranker", lambda _: reranker)
            assert product_vectors.main() == 0
            output = json.loads(capsys.readouterr().out)
            assert output["mode"] == "rerank"
            assert output["score_type"] == "cross_encoder_logit"
            assert output["reranker_version"] == reranker.version
            assert len(output["items"]) == 2
            assert output["items"][0]["product"]["title"] == preferred_title

            patch.setattr(product_vectors, "BgeReranker", BgeReranker)
            patch.setattr("huggingface_hub.snapshot_download", unavailable_for_reranker)
            assert product_vectors.main() == 1
            failure = capsys.readouterr()
            assert failure.out == ""
            assert "BGE-Reranker-v2-m3 model weights could not be loaded" in failure.err

    print(f"BGE reranker CPU/FP32: {reranker.version}, SHA-256 verified, torch={torch.__version__}")
    print(f"Raw Milvus RRF: {[(row['product']['title'], row['score']) for row in raw]}")
    print(f"Cross-encoder top 2: {[(row['product']['title'], row['score']) for row in ranked]}")
    print(f"Negation challenge: {[(row['product']['title'], row['score']) for row in challenge]}")
    print("MySQL filters: US/USD 3995 only; over budget and unknown price: no hits")
    print("Missing reranker snapshot: CLI exit 1, explicit error, no fallback output")
