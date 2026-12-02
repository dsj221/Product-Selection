from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from app.db.models import Dataset


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


UtcDateTime = Annotated[datetime, AfterValidator(as_utc)]
RecordID = Annotated[str, BeforeValidator(str)]
SourceKind = Literal["real", "synthetic", "unknown"]


class DatasetProvenance(BaseModel):
    version: str
    name: str
    source_kind: SourceKind
    source_url: str | None
    fetched_at: UtcDateTime | None
    checksum: str | None
    license_note: str | None

    @classmethod
    def from_record(cls, dataset: Dataset) -> "DatasetProvenance":
        kind = (dataset.manifest or {}).get("source_kind")
        return cls(
            version=dataset.version,
            name=dataset.name,
            source_kind=kind if kind in ("real", "synthetic") else "unknown",
            source_url=dataset.source_url,
            fetched_at=dataset.fetched_at,
            checksum=dataset.checksum,
            license_note=dataset.license_note,
        )


class ProductItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: RecordID
    title: str
    brand: str | None
    category: str | None
    marketplace: str
    platform: str
    price: Decimal | None
    currency: str | None
    avg_rating: Decimal | None
    image_url: str | None


class ProductDetails(ProductItem):
    platform_product_id: str
    description: str | None
    source_url: str | None
    review_count: int | None
    observed_at: UtcDateTime | None


class ProductPage(BaseModel):
    mode: Literal["api", "fixture"]
    items: list[ProductItem] = Field(default_factory=list)
    total: int = 0
    page: int
    page_size: int
    dataset_version: str | None = None
    dataset: DatasetProvenance | None = None


class ProductDetailResponse(BaseModel):
    dataset: DatasetProvenance
    product: ProductDetails
    stored_reviews: int
