from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints

from app.rag.filters import ProductFilterFields, ProductFilters, Version
from app.schemas.catalog import DatasetProvenance, ProductItem


class ProductSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1024)]
    dataset_version: Version
    filters: ProductFilterFields = Field(default_factory=ProductFilterFields)
    page: int = Field(default=1, strict=True, ge=1, le=1_000_000)
    page_size: int = Field(default=20, strict=True, ge=1, le=100)

    def scoped_filters(self) -> ProductFilters:
        return ProductFilters(dataset_version=self.dataset_version, **self.filters.model_dump())


class ProductSearchHit(BaseModel):
    product: ProductItem
    score: FiniteFloat


class ProductSearchPage(BaseModel):
    dataset_version: str
    dataset: DatasetProvenance
    embedding_version: str
    reranker_version: str
    score_type: Literal["cross_encoder_logit"] = "cross_encoder_logit"
    items: list[ProductSearchHit]
    total: int = Field(description="Number of ranked hits within the final TopK, before pagination")
    page: int
    page_size: int
