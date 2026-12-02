from dataclasses import dataclass
from typing import Literal

from pymilvus import AnnSearchRequest, RRFRanker

from app.rag.collections import DENSE_FIELD, SPARSE_FIELD, ProductVectorIndex
from app.rag.embeddings import EmbeddingPair
from app.rag.filters import ProductFilters

SearchMode = Literal["dense", "sparse", "hybrid"]


@dataclass(frozen=True)
class ProductHit:
    product_id: int
    score: float


def search_product_vectors(
    index: ProductVectorIndex,
    embedding: EmbeddingPair,
    filters: ProductFilters,
    mode: SearchMode = "hybrid",
) -> list[ProductHit]:
    settings = index.settings
    channel_limit = settings.retrieval_channel_topk
    expression, params = filters.expression(index.embedding_version)
    dense_params = {"metric_type": "COSINE", "params": {"ef": max(128, channel_limit)}}
    sparse_params = {"metric_type": "IP", "params": {}}
    options = {
        "output_fields": ["product_id"],
        "timeout": settings.milvus_search_timeout_seconds,
        "consistency_level": "Strong",
    }
    if mode == "hybrid":
        requests = [
            AnnSearchRequest(
                data=[list(embedding.dense)],
                anns_field=DENSE_FIELD,
                param=dense_params,
                limit=channel_limit,
                expr=expression,
                expr_params=params,
            ),
            AnnSearchRequest(
                data=[embedding.sparse],
                anns_field=SPARSE_FIELD,
                param=sparse_params,
                limit=channel_limit,
                expr=expression,
                expr_params=params,
            ),
        ]
        result = index.client.hybrid_search(
            index.name,
            reqs=requests,
            ranker=RRFRanker(k=settings.retrieval_rrf_k),
            limit=settings.retrieval_fused_topk,
            **options,
        )
    else:
        if mode == "dense":
            field, data, search_params = DENSE_FIELD, [list(embedding.dense)], dense_params
        elif mode == "sparse":
            field, data, search_params = SPARSE_FIELD, [embedding.sparse], sparse_params
        else:
            raise ValueError("Unknown search mode")
        result = index.client.search(
            index.name,
            data=data,
            anns_field=field,
            search_params=search_params,
            limit=channel_limit,
            filter=expression,
            filter_params=params,
            **options,
        )
    return [
        ProductHit(product_id=int(row["entity"]["product_id"]), score=float(row["distance"]))
        for row in (result[0] if result else [])
    ]
