import json
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pymilvus import DataType, MilvusClient

from app.config import Settings
from app.rag.embeddings import DENSE_DIMENSION, EmbeddingPair
from app.rag.filters import (
    MAX_INT64,
    Category,
    Currency,
    Marketplace,
    ProductFilters,
    Version,
    utf8_bytes,
)

PRODUCT_COLLECTION = "product_text_v1"
DENSE_FIELD = "dense_vector"
SPARSE_FIELD = "sparse_vector"
DENSE_INDEX = "dense_hnsw"
SPARSE_INDEX = "sparse_ip"


class IndexNotReady(RuntimeError):
    """The versioned vector collection is missing or does not cover the current snapshot."""


class ProductIndexRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    product_id: int = Field(strict=True, ge=1, le=MAX_INT64)
    dataset_version: Version
    category: Category
    marketplace: Marketplace
    currency: Currency | Literal["unknown"]
    price_minor: int = Field(strict=True, ge=-1, le=MAX_INT64)
    language: Annotated[str, AfterValidator(utf8_bytes(16))] = "unknown"
    rating_x10: int = Field(strict=True, ge=-1, le=50)
    observed_ts: int
    content_preview: Annotated[str, AfterValidator(utf8_bytes(4096))]


@dataclass(frozen=True)
class ProductVector:
    record: ProductIndexRecord
    embedding: EmbeddingPair


def product_vector_id(dataset_version: str, embedding_version: str, product_id: int) -> str:
    encoded = json.dumps([dataset_version, embedding_version, product_id], ensure_ascii=False)
    return sha256(encoded.encode("utf-8")).hexdigest()


class ProductVectorIndex:
    def __init__(self, client: MilvusClient, settings: Settings, embedding_version: str) -> None:
        self.client = client
        self.settings = settings
        self.embedding_version = utf8_bytes(128)(embedding_version)
        suffix = sha256(embedding_version.encode("utf-8")).hexdigest()[:16]
        self.name = f"{settings.milvus_collection_prefix}_{PRODUCT_COLLECTION}_{suffix}"
        self.description = f"{PRODUCT_COLLECTION} embedding={embedding_version}"

    def _check_identity(self) -> None:
        metadata = self.client.describe_collection(
            self.name, timeout=self.settings.milvus_index_timeout_seconds
        )
        if metadata["description"] != self.description:
            raise IndexNotReady(
                "Product collection embedding version differs from the requested version"
            )

    def ensure(self) -> None:
        timeout = self.settings.milvus_index_timeout_seconds
        if not self.client.has_collection(self.name, timeout=timeout):
            schema = self.client.create_schema(
                auto_id=False, enable_dynamic_field=False, description=self.description
            )
            schema.add_field("id", DataType.VARCHAR, is_primary=True, max_length=128)
            for field in ("product_id", "source_id", "price_minor", "rating_x10", "observed_ts"):
                schema.add_field(field, DataType.INT64)
            for field, limit in (
                ("dataset_version", 128),
                ("embedding_version", 128),
                ("category", 255),
                ("marketplace", 32),
                ("currency", 8),
                ("language", 16),
                ("content_preview", 4096),
            ):
                schema.add_field(field, DataType.VARCHAR, max_length=limit)
            schema.add_field(DENSE_FIELD, DataType.FLOAT_VECTOR, dim=DENSE_DIMENSION)
            schema.add_field(SPARSE_FIELD, DataType.SPARSE_FLOAT_VECTOR)
            self.client.create_collection(
                self.name, schema=schema, consistency_level="Strong", timeout=timeout
            )
        self._check_identity()

        existing = set(self.client.list_indexes(self.name, timeout=timeout))
        if {DENSE_INDEX, SPARSE_INDEX} - existing:
            params = self.client.prepare_index_params()
            if DENSE_INDEX not in existing:
                params.add_index(
                    field_name=DENSE_FIELD,
                    index_name=DENSE_INDEX,
                    index_type="HNSW",
                    metric_type="COSINE",
                    params={"M": 16, "efConstruction": 200},
                )
            if SPARSE_INDEX not in existing:
                params.add_index(
                    field_name=SPARSE_FIELD,
                    index_name=SPARSE_INDEX,
                    index_type="SPARSE_INVERTED_INDEX",
                    metric_type="IP",
                    params={"inverted_index_algo": "DAAT_MAXSCORE"},
                )
            self.client.create_index(self.name, params, timeout=timeout)
        self.client.load_collection(self.name, timeout=timeout)

    def load_existing(self) -> None:
        timeout = self.settings.milvus_index_timeout_seconds
        if not self.client.has_collection(self.name, timeout=timeout):
            raise IndexNotReady("Build the product vector index before searching")
        self._check_identity()
        self.client.load_collection(self.name, timeout=timeout)

    def upsert(self, products: Sequence[ProductVector]) -> None:
        if not products:
            return
        rows = []
        for vector in products:
            record = vector.record
            rows.append(
                {
                    **record.model_dump(),
                    "id": product_vector_id(
                        record.dataset_version, self.embedding_version, record.product_id
                    ),
                    "source_id": record.product_id,
                    "embedding_version": self.embedding_version,
                    DENSE_FIELD: list(vector.embedding.dense),
                    SPARSE_FIELD: vector.embedding.sparse,
                }
            )
        self.client.upsert(self.name, rows, timeout=self.settings.milvus_index_timeout_seconds)

    def count(self, dataset_version: str) -> int:
        expression, params = ProductFilters(dataset_version=dataset_version).expression(
            self.embedding_version
        )
        rows = self.client.query(
            self.name,
            filter=expression,
            filter_params=params,
            output_fields=["count(*)"],
            consistency_level="Strong",
            timeout=self.settings.milvus_search_timeout_seconds,
        )
        return int(rows[0]["count(*)"])

    def verify_coverage(self, dataset_version: str, expected: int) -> None:
        if self.count(dataset_version) != expected:
            raise IndexNotReady(
                "Product vector coverage differs from MySQL. Re-run index for this version."
            )
