import asyncio
from collections.abc import Sequence
from decimal import ROUND_HALF_UP

from pymilvus.exceptions import MilvusException
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models import Dataset, Product
from app.db.repositories import catalog
from app.rag.collections import IndexNotReady, ProductIndexRecord, ProductVector, ProductVectorIndex
from app.rag.embeddings import BgeM3Embedder, EmbeddingUnavailable, ProductEmbedder
from app.rag.filters import CURRENCIES, ProductFilters, minor_units
from app.rag.hybrid_retriever import ProductHit, SearchMode, search_product_vectors
from app.rag.milvus_client import connect_milvus
from app.rag.reranker import BgeReranker, ProductReranker, RerankerUnavailable
from app.schemas.catalog import DatasetProvenance, ProductItem, as_utc
from app.schemas.product_search import ProductSearchPage, ProductSearchRequest
from app.services.catalog import CatalogNotFound

INDEX_BATCH_SIZE = 128


def _product_text(product: Product) -> str:
    return "\n".join(
        value
        for value in (product.title, product.brand, product.category, product.description)
        if value
    )


def product_index_record(product: Product, version: str) -> ProductIndexRecord:
    # Truncate only preview text. An out-of-schema filter value must fail indexing.
    content = _product_text(product)
    rating = product.avg_rating
    return ProductIndexRecord(
        product_id=product.id,
        dataset_version=version,
        category=product.category or "unknown",
        marketplace=product.marketplace,
        currency=product.currency if product.currency in CURRENCIES else "unknown",
        price_minor=minor_units(product.price, product.currency),
        rating_x10=-1
        if rating is None
        else int(rating.scaleb(1).to_integral_value(rounding=ROUND_HALF_UP)),
        observed_ts=int(as_utc(product.observed_at).timestamp()) if product.observed_at else 0,
        content_preview=content.encode("utf-8")[:4096].decode("utf-8", errors="ignore"),
    )


def _index_batch(
    index: ProductVectorIndex, embedder: ProductEmbedder, records: Sequence[ProductIndexRecord]
) -> None:
    embeddings = embedder.encode([record.content_preview for record in records])
    index.upsert(
        [
            ProductVector(record, embedding)
            for record, embedding in zip(records, embeddings, strict=True)
        ]
    )


async def index_product_snapshot(
    session: AsyncSession, dataset: Dataset, index: ProductVectorIndex, embedder: ProductEmbedder
) -> int:
    if index.embedding_version != embedder.version:
        raise ValueError("Embedder version does not match product collection")
    await asyncio.to_thread(index.ensure)
    expected = await catalog.count_products(session, dataset.id)
    after_id = 0
    while products := await catalog.product_index_batch(
        session, dataset.id, after_id, INDEX_BATCH_SIZE
    ):
        records = [product_index_record(product, dataset.version) for product in products]
        await asyncio.to_thread(_index_batch, index, embedder, records)
        after_id = products[-1].id
    await asyncio.to_thread(
        index.client.flush, index.name, timeout=index.settings.milvus_index_timeout_seconds
    )
    await asyncio.to_thread(index.verify_coverage, dataset.version, expected)
    return expected


def _matches(product: Product, filters: ProductFilters) -> bool:
    if filters.category is not None and (product.category or "unknown") != filters.category:
        return False
    if filters.marketplace is not None and product.marketplace != filters.marketplace:
        return False
    if filters.currency is not None and product.currency != filters.currency:
        return False
    price = minor_units(product.price, product.currency)
    if filters.min_price_minor is not None and price < filters.min_price_minor:
        return False
    return filters.max_price_minor is None or 0 <= price <= filters.max_price_minor


async def hydrate_hits(
    session: AsyncSession,
    dataset_id: int,
    hits: Sequence[ProductHit],
    filters: ProductFilters,
    *,
    query: str = "",
    reranker: ProductReranker | None = None,
    top_k: int = 10,
    min_score: float | None = None,
) -> list[dict]:
    products = await catalog.products_by_id(
        session,
        dataset_id,
        [hit.product_id for hit in hits],
        include_description=reranker is not None,
    )
    candidates = [
        (product, hit.score)
        for hit in hits
        if (product := products.get(hit.product_id)) is not None and _matches(product, filters)
    ]
    if reranker is not None and candidates:
        passages = [_product_text(product) for product, _ in candidates]
        scores = await asyncio.to_thread(reranker.score, query, passages)
        # Stable sort retains the fused rank for equal cross-encoder scores.
        candidates = sorted(
            ((product, score) for (product, _), score in zip(candidates, scores, strict=True)),
            key=lambda candidate: candidate[1],
            reverse=True,
        )
        if min_score is not None:
            candidates = [candidate for candidate in candidates if candidate[1] >= min_score]
        candidates = candidates[:top_k]
    return [
        {"product": ProductItem.model_validate(product).model_dump(mode="json"), "score": score}
        for product, score in candidates
    ]


async def search_product_snapshot(
    session: AsyncSession,
    dataset: Dataset,
    index: ProductVectorIndex,
    embedder: ProductEmbedder,
    filters: ProductFilters,
    query: str,
    mode: SearchMode,
    *,
    reranker: ProductReranker | None = None,
) -> list[dict]:
    if filters.dataset_version != dataset.version or index.embedding_version != embedder.version:
        raise ValueError("Requested dataset or embedder does not match the index search")
    if reranker is not None and mode != "hybrid":
        raise ValueError("Product reranking requires hybrid retrieval")
    expected = await catalog.count_products(session, dataset.id)
    if expected == 0:
        return []
    await asyncio.to_thread(index.load_existing)
    await asyncio.to_thread(index.verify_coverage, dataset.version, expected)
    (embedding,) = await asyncio.to_thread(embedder.encode, [query])
    hits = await asyncio.to_thread(search_product_vectors, index, embedding, filters, mode)
    return await hydrate_hits(
        session,
        dataset.id,
        hits,
        filters,
        query=query,
        reranker=reranker,
        top_k=index.settings.retrieval_final_topk,
        min_score=index.settings.reranker_min_score,
    )


class ProductSearchUnavailable(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class ProductSearchService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._embedder = BgeM3Embedder(settings)
        self._reranker = BgeReranker(settings)
        self._index: ProductVectorIndex | None = None
        self._lock = asyncio.Lock()

    def _connect_index(self) -> ProductVectorIndex:
        client = connect_milvus(self.settings, timeout=self.settings.milvus_search_timeout_seconds)
        return ProductVectorIndex(client, self.settings, self._embedder.version)

    async def close(self) -> None:
        if self._index is not None:
            await asyncio.to_thread(self._index.client.close)

    async def search(
        self, session: AsyncSession, request: ProductSearchRequest
    ) -> ProductSearchPage:
        if self.settings.data_mode == "fixture":
            raise ProductSearchUnavailable("SEARCH_REQUIRES_API_MODE")
        # Share the lazy models and limit simultaneous CPU inference within this process.
        async with self._lock:
            dataset = await catalog.find_dataset(session, request.dataset_version)
            if dataset is None:
                raise CatalogNotFound
            try:
                if self._index is None:
                    self._index = await asyncio.to_thread(self._connect_index)
                hits = await search_product_snapshot(
                    session,
                    dataset,
                    self._index,
                    self._embedder,
                    request.scoped_filters(),
                    request.query,
                    "hybrid",
                    reranker=self._reranker,
                )
            except IndexNotReady as exc:
                raise ProductSearchUnavailable("SEARCH_INDEX_NOT_READY") from exc
            except MilvusException as exc:
                raise ProductSearchUnavailable("MILVUS_UNAVAILABLE") from exc
            except EmbeddingUnavailable as exc:
                raise ProductSearchUnavailable("EMBEDDING_UNAVAILABLE") from exc
            except RerankerUnavailable as exc:
                raise ProductSearchUnavailable("RERANKER_UNAVAILABLE") from exc

            offset = (request.page - 1) * request.page_size
            return ProductSearchPage(
                dataset_version=dataset.version,
                dataset=DatasetProvenance.from_record(dataset),
                embedding_version=self._embedder.version,
                reranker_version=self._reranker.version,
                items=hits[offset : offset + request.page_size],
                total=len(hits),
                page=request.page,
                page_size=request.page_size,
            )
