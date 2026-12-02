from decimal import Decimal
from hashlib import sha256
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StrictBool,
    StringConstraints,
    field_validator,
    model_validator,
)

SourceKind = Literal["synthetic", "real"]
SourceID = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
MarketKey = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
UnsignedCount = Annotated[int, Field(strict=True, ge=0, le=4_294_967_295)]


class CatalogInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DatasetInput(CatalogInput):
    version: SourceID
    name: str = Field(min_length=1, max_length=255)
    source_kind: SourceKind
    source_url: HttpUrl | None = None
    license_note: str = Field(min_length=1, max_length=4096)
    fetched_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def require_real_source(self) -> Self:
        if not self.license_note.strip():
            raise ValueError("license_note must contain provenance or permission information")
        if self.source_kind == "real" and self.source_url is None:
            raise ValueError("real datasets require a source_url")
        return self


class ProductKey(CatalogInput):
    platform: MarketKey
    marketplace: MarketKey = "unknown"
    platform_product_id: SourceID

    @field_validator("marketplace", mode="before")
    @classmethod
    def use_unknown_marketplace(cls, value: object) -> object:
        return "unknown" if value is None else value

    @property
    def key(self) -> tuple[str, str, str]:
        return self.platform, self.marketplace, self.platform_product_id


class ProductInput(ProductKey):
    title: str = Field(min_length=1, max_length=1024)
    brand: str | None = Field(default=None, max_length=255)
    category: str | None = Field(default=None, max_length=255)
    description: str | None = None
    image_url: HttpUrl | None = None
    price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    avg_rating: Decimal | None = Field(default=None, ge=0, le=5, max_digits=3, decimal_places=2)
    review_count: UnsignedCount | None = None
    source_url: HttpUrl | None = None
    observed_at: AwareDatetime | None = None


class ReviewInput(CatalogInput):
    product: ProductKey
    source_review_id: SourceID | None = None
    rating: Decimal | None = Field(default=None, ge=0, le=5, max_digits=2, decimal_places=1)
    title: str | None = Field(default=None, max_length=1024)
    content: str = Field(min_length=1)
    language: str | None = Field(default=None, max_length=16)
    helpful_votes: UnsignedCount | None = None
    verified_purchase: StrictBool | None = None
    reviewed_at: AwareDatetime | None = None

    @property
    def content_hash(self) -> str:
        return sha256(self.content.encode("utf-8")).hexdigest()

    @property
    def resolved_source_id(self) -> str:
        return self.source_review_id or f"sha256:{self.content_hash}"


class CatalogBundle(CatalogInput):
    format_version: Literal[1]
    dataset: DatasetInput
    products: list[ProductInput] = Field(min_length=1)
    reviews: list[ReviewInput]

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        product_keys = {product.key for product in self.products}
        if len(product_keys) != len(self.products):
            raise ValueError("duplicate product key")

        review_keys = set()
        for review in self.reviews:
            if review.product.key not in product_keys:
                raise ValueError("review references a product outside this bundle")
            review_key = (review.product.key, review.resolved_source_id)
            if review_key in review_keys:
                raise ValueError("duplicate review key")
            review_keys.add(review_key)
        return self
