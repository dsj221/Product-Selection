from collections.abc import Sequence
from functools import cached_property
from math import isfinite
from typing import TYPE_CHECKING, Protocol

from app.config import Settings

if TYPE_CHECKING:
    from transformers import PreTrainedModel, PreTrainedTokenizerBase

RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"
RERANKER_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
RERANKER_SNAPSHOT_FILES = (
    "config.json",
    "model.safetensors",
    "sentencepiece.bpe.model",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
)


class RerankerUnavailable(RuntimeError):
    """The pinned cross-encoder could not load or score candidates."""


class ProductReranker(Protocol):
    def score(self, query: str, passages: Sequence[str]) -> list[float]:
        """Return one relevance logit per passage in input order."""


class BgeReranker:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def version(self) -> str:
        return f"bge-reranker-v2-m3-{RERANKER_REVISION}-fp32-l{self.settings.reranker_max_length}"

    @cached_property
    def _components(self) -> tuple["PreTrainedModel", "PreTrainedTokenizerBase"]:
        import torch
        from huggingface_hub import snapshot_download
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        snapshot = snapshot_download(
            RERANKER_MODEL,
            revision=RERANKER_REVISION,
            allow_patterns=list(RERANKER_SNAPSHOT_FILES),
        )
        tokenizer = AutoTokenizer.from_pretrained(
            snapshot, trust_remote_code=False, local_files_only=True
        )
        model = AutoModelForSequenceClassification.from_pretrained(
            snapshot,
            trust_remote_code=False,
            local_files_only=True,
            use_safetensors=True,
            dtype=torch.float32,
        )
        return model.to(device="cpu").eval(), tokenizer

    def score(self, query: str, passages: Sequence[str]) -> list[float]:
        if not passages:
            return []
        try:
            import torch
        except ImportError as exc:
            raise RerankerUnavailable(
                "Install the locked BGE extra with uv sync --locked --extra bge"
            ) from exc
        try:
            model, tokenizer = self._components
        except Exception as exc:
            raise RerankerUnavailable(
                "BGE-Reranker-v2-m3 model weights could not be loaded"
            ) from exc

        scores: list[float] = []
        batch_size = self.settings.reranker_batch_size
        try:
            with torch.inference_mode():
                for start in range(0, len(passages), batch_size):
                    batch = list(passages[start : start + batch_size])
                    inputs = tokenizer(
                        [query] * len(batch),
                        text_pair=batch,
                        padding=True,
                        truncation=True,
                        max_length=self.settings.reranker_max_length,
                        return_tensors="pt",
                    )
                    logits = model(**inputs).logits
                    if logits.shape != (len(batch), 1):
                        raise ValueError("Expected one reranker logit per query-passage pair")
                    scores.extend(logits.squeeze(-1).tolist())
            if any(not isfinite(score) for score in scores):
                raise ValueError("Reranker logits must be finite")
        except Exception as exc:
            raise RerankerUnavailable("BGE-Reranker-v2-m3 could not score candidates") from exc
        return scores
