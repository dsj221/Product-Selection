import argparse
import asyncio
import json
import sys

from pydantic import ValidationError
from pymilvus.exceptions import MilvusException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.repositories.catalog import find_dataset
from app.db.session import create_mysql_engine
from app.rag.collections import IndexNotReady, ProductVectorIndex
from app.rag.embeddings import BgeM3Embedder, EmbeddingUnavailable
from app.rag.filters import ProductFilters
from app.rag.milvus_client import milvus_connection
from app.rag.reranker import BgeReranker, RerankerUnavailable
from app.schemas.catalog import DatasetProvenance
from app.services.catalog import CatalogNotFound
from app.services.product_search import index_product_snapshot, search_product_snapshot

SCORE_TYPES = {
    "dense": "cosine",
    "sparse": "inner_product",
    "hybrid": "rrf",
    "rerank": "cross_encoder_logit",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Index and search MySQL product snapshots in Milvus."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    index = commands.add_parser("index", help="Upsert a versioned product snapshot")
    search = commands.add_parser("search", help="Retrieve product candidates")
    for command in (index, search):
        command.add_argument("--dataset-version", required=True)
    search.add_argument("--query", required=True)
    search.add_argument("--mode", choices=SCORE_TYPES, default="hybrid")
    search.add_argument("--category")
    search.add_argument("--marketplace")
    search.add_argument("--currency")
    search.add_argument("--min-price-minor", type=int)
    search.add_argument("--max-price-minor", type=int)
    return parser.parse_args()


async def run(
    settings: Settings,
    index: ProductVectorIndex,
    embedder: BgeM3Embedder,
    filters: ProductFilters,
    args: argparse.Namespace,
) -> dict:
    engine = create_mysql_engine(settings)
    try:
        async with AsyncSession(engine) as session:
            dataset = await find_dataset(session, filters.dataset_version)
            if dataset is None:
                raise CatalogNotFound
            result = {
                "dataset": DatasetProvenance.from_record(dataset).model_dump(mode="json"),
                "collection": index.name,
                "embedding_version": index.embedding_version,
            }
            if args.command == "index":
                result["indexed"] = await index_product_snapshot(session, dataset, index, embedder)
            else:
                result["mode"] = args.mode
                result["score_type"] = SCORE_TYPES[args.mode]
                reranker = None
                retrieval_mode = args.mode
                if args.mode == "rerank":
                    reranker = BgeReranker(settings)
                    retrieval_mode = "hybrid"
                    result["reranker_version"] = reranker.version
                result["items"] = await search_product_snapshot(
                    session,
                    dataset,
                    index,
                    embedder,
                    filters,
                    args.query,
                    retrieval_mode,
                    reranker=reranker,
                )
            return result
    finally:
        await engine.dispose()


def main() -> int:
    args = parse_args()
    try:
        settings = Settings()
        filters = ProductFilters(
            dataset_version=args.dataset_version,
            **{
                name: getattr(args, name, None)
                for name in (
                    "category",
                    "marketplace",
                    "currency",
                    "min_price_minor",
                    "max_price_minor",
                )
            },
        )
    except ValidationError as exc:
        errors = [
            f"{'.'.join(map(str, item['loc']))} {item['msg']}".strip() for item in exc.errors()
        ]
        print("\n".join(errors), file=sys.stderr)
        return 2
    if args.command == "search" and not args.query.strip():
        print("Search query cannot be empty", file=sys.stderr)
        return 2

    embedder = BgeM3Embedder(settings)
    try:
        with milvus_connection(settings, timeout=settings.milvus_search_timeout_seconds) as client:
            index = ProductVectorIndex(client, settings, embedder.version)
            result = asyncio.run(run(settings, index, embedder, filters, args))
    except CatalogNotFound:
        print("The requested MySQL dataset version is not ready", file=sys.stderr)
        return 1
    except (IndexNotReady, EmbeddingUnavailable, RerankerUnavailable) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (MilvusException, SQLAlchemyError, ValueError) as exc:
        print(f"Product vector operation failed ({type(exc).__name__})", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
