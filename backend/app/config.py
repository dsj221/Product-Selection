from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, FiniteFloat, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_mode: Literal["api", "fixture"] = "api"
    mysql_host: str = "127.0.0.1"
    mysql_port: int = Field(default=3306, ge=1, le=65535)
    mysql_database: str = "globalscout"
    mysql_user: str = "globalscout"
    mysql_password: SecretStr = SecretStr("")
    redis_host: str = "127.0.0.1"
    redis_port: int = Field(default=6379, ge=1, le=65535)
    milvus_host: str = "127.0.0.1"
    milvus_port: int = Field(default=19530, ge=1, le=65535)
    milvus_token: SecretStr = SecretStr("")
    milvus_db: str = "default"
    milvus_collection_prefix: str = Field(
        default="globalscout", pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,79}$"
    )
    milvus_search_timeout_seconds: float = Field(default=10, gt=0, le=60)
    milvus_index_timeout_seconds: float = Field(default=60, gt=0, le=300)
    retrieval_channel_topk: int = Field(default=50, ge=1, le=200)
    retrieval_fused_topk: int = Field(default=30, ge=1, le=200)
    retrieval_final_topk: int = Field(default=10, ge=1, le=200)
    retrieval_rrf_k: int = Field(default=60, ge=1, le=500)
    embedding_max_length: int = Field(default=512, ge=8, le=8192)
    embedding_batch_size: int = Field(default=8, ge=1, le=64)
    reranker_max_length: int = Field(default=512, ge=8, le=8192)
    reranker_batch_size: int = Field(default=8, ge=1, le=64)
    reranker_min_score: FiniteFloat | None = None
    health_timeout_seconds: float = Field(default=2, gt=0, le=10)
    llm_provider: Literal["disabled", "openai_compatible"] = "disabled"
    llm_base_url: AnyHttpUrl | None = None
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    llm_model_version: str = ""
    llm_timeout_seconds: float = Field(default=30, gt=0, le=120)
    llm_max_output_tokens: int = Field(default=1024, ge=1, le=4096)
    llm_max_review_chars: int = Field(default=12000, ge=1, le=20000)
    llm_max_concurrency: int = Field(default=2, ge=1, le=16)

    @property
    def mysql_url(self) -> URL:
        return URL.create(
            "mysql+asyncmy",
            username=self.mysql_user,
            password=self.mysql_password.get_secret_value(),
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database,
            query={"charset": "utf8mb4"},
        )
