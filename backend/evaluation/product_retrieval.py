import argparse
import asyncio
import json
from collections.abc import Sequence
from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from subprocess import check_output
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.repositories import catalog
from app.db.repositories.catalog_import import import_catalog
from app.db.session import create_mysql_engine
from app.rag.collections import ProductVectorIndex
from app.rag.embeddings import BgeM3Embedder
from app.rag.filters import ProductFilters
from app.rag.hybrid_retriever import search_product_vectors
from app.rag.milvus_client import milvus_connection
from app.rag.reranker import BgeReranker
from app.schemas.catalog_import import CatalogBundle
from app.services.product_search import hydrate_hits, index_product_snapshot, product_index_record
from evaluation.ranking import (
    BM25_B,
    BM25_K1,
    KEYWORD_BASELINE,
    KeywordBaseline,
    RankedProduct,
    RetrievalMetrics,
    macro_average,
    score_ranking,
)
from pipelines.import_catalog import load_bundle

FIXTURES = Path(__file__).with_name("fixtures")
CATALOG = FIXTURES / "product_retrieval_catalog.json"
QRELS = FIXTURES / "product_retrieval_qrels.json"
METHODS = ("keyword", "dense", "hybrid", "hybrid_rerank")
RANK_DEPTH = 30
Grade = Annotated[int, Field(strict=True, ge=0, le=2)]


class QueryJudgment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    grades: dict[str, Grade]
    rationale: str = Field(min_length=1)


class NegationCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query_id: str
    irrelevant_product_id: str


class Benchmark(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format_version: Literal[1]
    benchmark_id: str
    dataset_version: str
    catalog_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    label_origin: str
    embedding_version: str
    reranker_version: str
    negation_case: NegationCase
    queries: list[QueryJudgment] = Field(min_length=1)


def load_benchmark(
    catalog_path: Path = CATALOG, qrels_path: Path = QRELS
) -> tuple[Benchmark, CatalogBundle, str]:
    bundle, checksum = load_bundle(catalog_path)
    judgments = qrels_path.read_bytes()
    benchmark = Benchmark.model_validate_json(judgments)
    if (
        bundle.dataset.source_kind != "synthetic"
        or bundle.dataset.version != benchmark.dataset_version
        or checksum != benchmark.catalog_sha256
    ):
        raise ValueError("Catalog provenance differs from the pinned synthetic benchmark")
    pool = {product.platform_product_id for product in bundle.products}
    if len(pool) != len(bundle.products) or not 10 < len(pool) <= RANK_DEPTH:
        raise ValueError("Benchmark must use unique product IDs and a pool between 11 and 30")
    queries = {query.id: query for query in benchmark.queries}
    if len(queries) != len(benchmark.queries):
        raise ValueError("Benchmark query IDs must be unique")
    for query in queries.values():
        if query.grades.keys() - pool or not any(query.grades.values()):
            raise ValueError(f"Invalid candidates or missing positive judgments for {query.id}")
    case = benchmark.negation_case
    if (
        case.query_id not in queries
        or queries[case.query_id].grades.get(case.irrelevant_product_id) != 0
    ):
        raise ValueError("The negation case must explicitly label an irrelevant in-pool product")
    return benchmark, bundle, sha256(judgments).hexdigest()


def _hydrated_ranking(hits: Sequence[dict], identifiers: dict[int, str]) -> list[RankedProduct]:
    return [RankedProduct(identifiers[int(row["product"]["id"])], row["score"]) for row in hits]


async def evaluate(
    benchmark: Benchmark,
    bundle: CatalogBundle,
    settings: Settings,
    index: ProductVectorIndex,
    embedder: BgeM3Embedder,
    reranker: BgeReranker,
) -> dict:
    engine = create_mysql_engine(settings)
    try:
        await import_catalog(engine, bundle, benchmark.catalog_sha256)
        async with AsyncSession(engine) as session:
            dataset = await catalog.find_dataset(session, benchmark.dataset_version)
            if dataset is None or dataset.checksum != benchmark.catalog_sha256:
                raise ValueError("MySQL did not return the pinned evaluation snapshot")
            products = await catalog.product_index_batch(session, dataset.id, 0, RANK_DEPTH + 1)
            identifiers = {row.id: row.platform_product_id for row in products}
            pool = {row.platform_product_id for row in bundle.products}
            if len(identifiers) != len(pool) or set(identifiers.values()) != pool:
                raise ValueError("MySQL product IDs differ from the pinned candidate pool")
            keyword = KeywordBaseline(
                {
                    row.platform_product_id: product_index_record(
                        row, dataset.version
                    ).content_preview
                    for row in products
                }
            )
            await index_product_snapshot(session, dataset, index, embedder)
            filters = ProductFilters(dataset_version=dataset.version)
            metrics: dict[str, list[RetrievalMetrics]] = {method: [] for method in METHODS}
            per_query = []
            negation = {}
            for query in benchmark.queries:
                (embedding,) = await asyncio.to_thread(embedder.encode, [query.text])
                dense = await asyncio.to_thread(
                    search_product_vectors, index, embedding, filters, "dense"
                )
                fused = await asyncio.to_thread(
                    search_product_vectors, index, embedding, filters, "hybrid"
                )
                rankings = {
                    "keyword": keyword.search(query.text, RANK_DEPTH),
                    "dense": _hydrated_ranking(
                        await hydrate_hits(session, dataset.id, dense, filters), identifiers
                    ),
                    "hybrid": _hydrated_ranking(
                        await hydrate_hits(session, dataset.id, fused, filters), identifiers
                    ),
                    "hybrid_rerank": _hydrated_ranking(
                        await hydrate_hits(
                            session,
                            dataset.id,
                            fused,
                            filters,
                            query=query.text,
                            reranker=reranker,
                            top_k=RANK_DEPTH,
                        ),
                        identifiers,
                    ),
                }
                entries = {}
                for method, hits in rankings.items():
                    ranked_ids = [hit.product_id for hit in hits]
                    scores = score_ranking(ranked_ids, query.grades)
                    metrics[method].append(scores)
                    entries[method] = {
                        "metrics": asdict(scores),
                        "ranking": [asdict(hit) for hit in hits],
                    }
                    if query.id == benchmark.negation_case.query_id:
                        false_id = benchmark.negation_case.irrelevant_product_id
                        negation[method] = {
                            "irrelevant_rank": ranked_ids.index(false_id) + 1
                            if false_id in ranked_ids
                            else None,
                            "first_relevant_rank": next(
                                (
                                    rank
                                    for rank, product_id in enumerate(ranked_ids, 1)
                                    if query.grades.get(product_id, 0) > 0
                                ),
                                None,
                            ),
                            "top3": ranked_ids[:3],
                        }
                per_query.append(
                    {
                        "query_id": query.id,
                        "query": query.text,
                        "grades": query.grades,
                        "rationale": query.rationale,
                        "methods": entries,
                    }
                )
            return {
                "candidate_ids": sorted(pool),
                "mysql_version": await session.scalar(text("SELECT VERSION()")),
                "milvus_version": await asyncio.to_thread(
                    index.client.get_server_version, timeout=settings.milvus_search_timeout_seconds
                ),
                "aggregate": {
                    method: asdict(macro_average(values)) for method, values in metrics.items()
                },
                "negation_case": {**benchmark.negation_case.model_dump(), "methods": negation},
                "per_query": per_query,
            }
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate a pinned synthetic product retrieval benchmark."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--validate-only", action="store_true")
    mode.add_argument(
        "--output", type=Path, help="Write the measured rankings and metrics as JSON."
    )
    args = parser.parse_args()

    benchmark, bundle, judgment_sha = load_benchmark()
    settings = Settings(
        milvus_collection_prefix=f"globalscout_eval_{benchmark.catalog_sha256[:12]}",
        retrieval_channel_topk=50,
        retrieval_fused_topk=RANK_DEPTH,
        retrieval_final_topk=RANK_DEPTH,
        retrieval_rrf_k=60,
        embedding_max_length=512,
        embedding_batch_size=8,
        reranker_max_length=512,
        reranker_batch_size=8,
        reranker_min_score=None,
    )
    embedder, reranker = BgeM3Embedder(settings), BgeReranker(settings)
    if (embedder.version, reranker.version) != (
        benchmark.embedding_version,
        benchmark.reranker_version,
    ):
        raise ValueError("Search models differ from the pinned benchmark versions")

    manifest = {
        "benchmark_id": benchmark.benchmark_id,
        "dataset_version": benchmark.dataset_version,
        "source_kind": bundle.dataset.source_kind,
        "catalog_sha256": benchmark.catalog_sha256,
        "qrels_sha256": judgment_sha,
        "label_origin": benchmark.label_origin,
        "candidate_count": len(bundle.products),
        "query_count": len(benchmark.queries),
        "embedding_version": embedder.version,
        "reranker_version": reranker.version,
        "keyword_baseline": {"version": KEYWORD_BASELINE, "k1": BM25_K1, "b": BM25_B},
        "rank_depth": RANK_DEPTH,
        "channel_topk": settings.retrieval_channel_topk,
        "fused_topk": settings.retrieval_fused_topk,
        "rrf_k": settings.retrieval_rrf_k,
        "random_seed": None,
    }
    if args.validate_only:
        print(json.dumps(manifest))
        return
    manifest["git_commit"] = check_output(
        ["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent, text=True
    ).strip()
    manifest["dependencies"] = {
        name: version(name) for name in ("torch", "transformers", "FlagEmbedding", "pymilvus")
    }
    with milvus_connection(settings, timeout=settings.milvus_search_timeout_seconds) as client:
        index = ProductVectorIndex(client, settings, embedder.version)
        result = asyncio.run(evaluate(benchmark, bundle, settings, index, embedder, reranker))
    args.output.write_text(
        json.dumps({"manifest": manifest, **result}, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "manifest": manifest,
                "aggregate": result["aggregate"],
                "negation_case": result["negation_case"],
            },
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
