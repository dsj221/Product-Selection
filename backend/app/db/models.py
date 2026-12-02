from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CHAR,
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, DECIMAL, INTEGER, LONGTEXT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

IDENTIFIER_COLLATION = "utf8mb4_0900_bin"
TABLE_OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


class Base(DeclarativeBase):
    pass


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (UniqueConstraint("version", name="uq_datasets_version"), TABLE_OPTIONS)

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True)
    version: Mapped[str] = mapped_column(String(128, collation=IDENTIFIER_COLLATION))
    name: Mapped[str] = mapped_column(String(255))
    source_url: Mapped[str | None] = mapped_column(Text)
    license_note: Mapped[str | None] = mapped_column(Text)
    checksum: Mapped[str | None] = mapped_column(CHAR(64))
    fetched_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))
    manifest: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(32), server_default="ready")
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), server_default=text("CURRENT_TIMESTAMP(6)")
    )


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint(
            "dataset_id",
            "platform",
            "marketplace",
            "platform_product_id",
            name="uq_products_source",
        ),
        Index("ix_products_dataset_category", "dataset_id", "category"),
        Index("ix_products_dataset_market_category", "dataset_id", "marketplace", "category"),
        CheckConstraint("price IS NULL OR price >= 0", name="ck_products_price"),
        CheckConstraint(
            "avg_rating IS NULL OR avg_rating BETWEEN 0 AND 5", name="ck_products_rating"
        ),
        TABLE_OPTIONS,
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True)
    dataset_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("datasets.id", name="fk_products_dataset")
    )
    platform: Mapped[str] = mapped_column(String(32, collation=IDENTIFIER_COLLATION))
    marketplace: Mapped[str] = mapped_column(
        String(32, collation=IDENTIFIER_COLLATION), server_default="unknown"
    )
    platform_product_id: Mapped[str] = mapped_column(String(128, collation=IDENTIFIER_COLLATION))
    title: Mapped[str] = mapped_column(String(1024))
    brand: Mapped[str | None] = mapped_column(String(255))
    category: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(LONGTEXT)
    image_url: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal | None] = mapped_column(DECIMAL(12, 2))
    currency: Mapped[str | None] = mapped_column(CHAR(3))
    avg_rating: Mapped[Decimal | None] = mapped_column(DECIMAL(3, 2))
    review_count: Mapped[int | None] = mapped_column(INTEGER(unsigned=True))
    source_url: Mapped[str | None] = mapped_column(Text)
    observed_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), server_default=text("CURRENT_TIMESTAMP(6)")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), server_default=text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")
    )


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("product_id", "source_review_id", name="uq_reviews_source"),
        Index("ix_reviews_product_rating", "product_id", "rating"),
        Index("ix_reviews_product_time", "product_id", "reviewed_at"),
        CheckConstraint("rating IS NULL OR rating BETWEEN 0 AND 5", name="ck_reviews_rating"),
        TABLE_OPTIONS,
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True)
    product_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("products.id", name="fk_reviews_product")
    )
    source_review_id: Mapped[str] = mapped_column(String(128, collation=IDENTIFIER_COLLATION))
    content_hash: Mapped[str] = mapped_column(CHAR(64))
    rating: Mapped[Decimal | None] = mapped_column(DECIMAL(2, 1))
    title: Mapped[str | None] = mapped_column(String(1024))
    content: Mapped[str] = mapped_column(LONGTEXT)
    language: Mapped[str | None] = mapped_column(String(16))
    helpful_votes: Mapped[int | None] = mapped_column(INTEGER(unsigned=True))
    verified_purchase: Mapped[bool | None] = mapped_column(Boolean)
    reviewed_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), server_default=text("CURRENT_TIMESTAMP(6)")
    )
