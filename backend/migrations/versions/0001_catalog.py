"""Create datasets, products and reviews."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0001_catalog"
down_revision = None
branch_labels = None
depends_on = None

IDENTIFIER_COLLATION = "utf8mb4_0900_bin"
TABLE_OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def upgrade() -> None:
    op.create_table(
        "datasets",
        sa.Column("id", mysql.BIGINT(unsigned=True), primary_key=True),
        sa.Column("version", sa.String(128, collation=IDENTIFIER_COLLATION), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("source_url", sa.Text()),
        sa.Column("license_note", sa.Text()),
        sa.Column("checksum", sa.CHAR(64)),
        sa.Column("fetched_at", mysql.DATETIME(fsp=6)),
        sa.Column("manifest", sa.JSON()),
        sa.Column("status", sa.String(32), nullable=False, server_default="ready"),
        sa.Column(
            "created_at",
            mysql.DATETIME(fsp=6),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP(6)"),
        ),
        sa.UniqueConstraint("version", name="uq_datasets_version"),
        **TABLE_OPTIONS,
    )
    op.create_table(
        "products",
        sa.Column("id", mysql.BIGINT(unsigned=True), primary_key=True),
        sa.Column("dataset_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("platform", sa.String(32, collation=IDENTIFIER_COLLATION), nullable=False),
        sa.Column(
            "marketplace",
            sa.String(32, collation=IDENTIFIER_COLLATION),
            nullable=False,
            server_default="unknown",
        ),
        sa.Column(
            "platform_product_id", sa.String(128, collation=IDENTIFIER_COLLATION), nullable=False
        ),
        sa.Column("title", sa.String(1024), nullable=False),
        sa.Column("brand", sa.String(255)),
        sa.Column("category", sa.String(255)),
        sa.Column("description", mysql.LONGTEXT()),
        sa.Column("image_url", sa.Text()),
        sa.Column("price", mysql.DECIMAL(12, 2)),
        sa.Column("currency", sa.CHAR(3)),
        sa.Column("avg_rating", mysql.DECIMAL(3, 2)),
        sa.Column("review_count", mysql.INTEGER(unsigned=True)),
        sa.Column("source_url", sa.Text()),
        sa.Column("observed_at", mysql.DATETIME(fsp=6)),
        sa.Column(
            "created_at",
            mysql.DATETIME(fsp=6),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP(6)"),
        ),
        sa.Column(
            "updated_at",
            mysql.DATETIME(fsp=6),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"),
        ),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], name="fk_products_dataset"),
        sa.UniqueConstraint(
            "dataset_id",
            "platform",
            "marketplace",
            "platform_product_id",
            name="uq_products_source",
        ),
        sa.CheckConstraint("price IS NULL OR price >= 0", name="ck_products_price"),
        sa.CheckConstraint(
            "avg_rating IS NULL OR avg_rating BETWEEN 0 AND 5", name="ck_products_rating"
        ),
        **TABLE_OPTIONS,
    )
    op.create_index("ix_products_dataset_category", "products", ["dataset_id", "category"])
    op.create_index(
        "ix_products_dataset_market_category", "products", ["dataset_id", "marketplace", "category"]
    )
    op.create_table(
        "reviews",
        sa.Column("id", mysql.BIGINT(unsigned=True), primary_key=True),
        sa.Column("product_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column(
            "source_review_id", sa.String(128, collation=IDENTIFIER_COLLATION), nullable=False
        ),
        sa.Column("content_hash", sa.CHAR(64), nullable=False),
        sa.Column("rating", mysql.DECIMAL(2, 1)),
        sa.Column("title", sa.String(1024)),
        sa.Column("content", mysql.LONGTEXT(), nullable=False),
        sa.Column("language", sa.String(16)),
        sa.Column("helpful_votes", mysql.INTEGER(unsigned=True)),
        sa.Column("verified_purchase", sa.Boolean()),
        sa.Column("reviewed_at", mysql.DATETIME(fsp=6)),
        sa.Column(
            "created_at",
            mysql.DATETIME(fsp=6),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP(6)"),
        ),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], name="fk_reviews_product"),
        sa.UniqueConstraint("product_id", "source_review_id", name="uq_reviews_source"),
        sa.CheckConstraint("rating IS NULL OR rating BETWEEN 0 AND 5", name="ck_reviews_rating"),
        **TABLE_OPTIONS,
    )
    op.create_index("ix_reviews_product_rating", "reviews", ["product_id", "rating"])
    op.create_index("ix_reviews_product_time", "reviews", ["product_id", "reviewed_at"])


def downgrade() -> None:
    op.drop_table("reviews")
    op.drop_table("products")
    op.drop_table("datasets")
