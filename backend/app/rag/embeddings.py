from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import Protocol

from app.config import Settings

BGE_MODEL = "BAAI/bge-m3"
BGE_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
DENSE_DIMENSION = 1024


class EmbeddingUnavailable(RuntimeError):
    """The locked embedding model cannot be loaded or run."""


@dataclass(frozen=True)
class EmbeddingPair:
    dense: tuple[float, ...]
    sparse: dict[int, float]

    def __post_init__(self) -> None:
        if (
            len(self.dense) != DENSE_DIMENSION
            or not all(isfinite(value) and abs(value) <= 1.0 + 1e-5 for value in self.dense)
            or not any(self.dense)
        ):
            raise ValueError("Expected a nonzero, finite 1024-dimensional dense embedding")
        if not self.sparse or any(
            type(token) is not int
            or not 0 <= token < 2**32 - 1
            or not isfinite(weight)
            or not 0 < weight < 3.4e38
            for token, weight in self.sparse.items()
        ):
            raise ValueError("Expected nonempty, positive learned sparse token weights")
        # PyMilvus requires float values in sparse row dictionaries.
        object.__setattr__(self, "dense", tuple(float(value) for value in self.dense))
        object.__setattr__(
            self, "sparse", {token: float(weight) for token, weight in self.sparse.items()}
        )


class EmbeddingModel(Protocol):
    def encode(
        self,
        sentences: list[str],
        *,
        batch_size: int,
        max_length: int,
        return_dense: bool,
        return_sparse: bool,
        return_colbert_vecs: bool,
    ) -> Mapping[str, Sequence]:
        """Return BGE-M3 dense vectors and lexical weights for all input texts."""


class ProductEmbedder(Protocol):
    @property
    def version(self) -> str: ...

    def encode(self, texts: Sequence[str]) -> list[EmbeddingPair]: ...


class BgeM3Embedder:
    def __init__(self, settings: Settings, model: EmbeddingModel | None = None) -> None:
        self.settings = settings
        self.model = model

    @property
    def version(self) -> str:
        return (
            f"bge-m3-{BGE_REVISION}-flag1.4.2-cls-fp32-l{self.settings.embedding_max_length}"
            "-product-v1"
        )

    def _load(self) -> EmbeddingModel:
        try:
            from FlagEmbedding import BGEM3FlagModel
            from huggingface_hub import snapshot_download
        except ImportError as exc:
            raise EmbeddingUnavailable(
                "Install the locked BGE extra with uv sync --locked --extra bge"
            ) from exc

        snapshot = Path(
            snapshot_download(
                BGE_MODEL,
                revision=BGE_REVISION,
                allow_patterns=[
                    "config.json",
                    "pytorch_model.bin",
                    "sparse_linear.pt",
                    "colbert_linear.pt",
                    "sentencepiece.bpe.model",
                    "special_tokens_map.json",
                    "tokenizer.json",
                    "tokenizer_config.json",
                ],
            )
        )
        # FlagEmbedding initializes both heads randomly if either head file is missing.
        for filename in ("pytorch_model.bin", "sparse_linear.pt", "colbert_linear.pt"):
            weight = snapshot / filename
            if not weight.is_file() or weight.stat().st_size == 0:
                raise EmbeddingUnavailable(
                    f"BGE-M3 snapshot is missing required weights: {filename}"
                )
        return BGEM3FlagModel(
            str(snapshot),
            devices="cpu",
            use_fp16=False,
            normalize_embeddings=True,
            pooling_method="cls",
            trust_remote_code=False,
        )

    def encode(self, texts: Sequence[str]) -> list[EmbeddingPair]:
        if not texts or any(not text.strip() for text in texts):
            raise ValueError("Embedding inputs must be nonempty texts")
        try:
            if self.model is None:
                self.model = self._load()
            output = self.model.encode(
                list(texts),
                batch_size=self.settings.embedding_batch_size,
                max_length=self.settings.embedding_max_length,
                return_dense=True,
                return_sparse=True,
                return_colbert_vecs=False,
            )
            pairs = [
                EmbeddingPair(
                    tuple(float(value) for value in dense),
                    {int(token): float(weight) for token, weight in weights.items() if weight},
                )
                for dense, weights in zip(
                    output["dense_vecs"], output["lexical_weights"], strict=True
                )
            ]
            if len(pairs) != len(texts):
                raise ValueError("Embedding output count does not match input")
            return pairs
        except EmbeddingUnavailable:
            raise
        except Exception as exc:
            raise EmbeddingUnavailable(
                "BGE-M3 could not produce valid dense and sparse vectors"
            ) from exc
