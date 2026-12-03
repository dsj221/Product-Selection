import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import fsum, log1p, log2
from statistics import mean
from unicodedata import normalize

KEYWORD_BASELINE = "bm25-unicode-han-bigram-v1"
BM25_K1 = 1.2
BM25_B = 0.75
TOKENS = re.compile(r"[\u3400-\u9fff]+|[a-z0-9]+")
STOP_WORDS = frozenset(
    "a an and are can for has in is it of on that the to what which with".split()
)


@dataclass(frozen=True)
class RankedProduct:
    product_id: str
    score: float


@dataclass(frozen=True)
class RetrievalMetrics:
    recall_at_10: float
    ndcg_at_10: float
    mrr: float


def tokenize(text: str) -> list[str]:
    terms: list[str] = []
    for token in TOKENS.findall(normalize("NFKC", text).casefold()):
        if token[0] >= "\u3400" and len(token) > 1:
            terms.extend(token[at : at + 2] for at in range(len(token) - 1))
        elif token not in STOP_WORDS:
            terms.append(token)
    return terms


class KeywordBaseline:
    def __init__(self, documents: Mapping[str, str]) -> None:
        self.counts = {
            product_id: Counter(tokenize(text)) for product_id, text in documents.items()
        }
        self.lengths = {product_id: counts.total() for product_id, counts in self.counts.items()}
        self.avg_length = mean(self.lengths.values()) if self.lengths else 0
        self.df = Counter(term for counts in self.counts.values() for term in counts)

    def search(self, query: str, limit: int) -> list[RankedProduct]:
        if not self.avg_length:
            return []
        weights = {
            term: log1p((len(self.counts) - df + 0.5) / (df + 0.5))
            for term in dict.fromkeys(tokenize(query))
            if (df := self.df[term])
        }
        hits = []
        for product_id, counts in self.counts.items():
            norm = BM25_K1 * (1 - BM25_B + BM25_B * self.lengths[product_id] / self.avg_length)
            score = fsum(
                weight * frequency * (BM25_K1 + 1) / (frequency + norm)
                for term, weight in weights.items()
                if (frequency := counts[term])
            )
            if score > 0:
                hits.append(RankedProduct(product_id, score))
        return sorted(hits, key=lambda hit: (-hit.score, hit.product_id))[:limit]


def _dcg(grades: Sequence[int], cutoff: int) -> float:
    return fsum((2**grade - 1) / log2(rank + 2) for rank, grade in enumerate(grades[:cutoff]))


def score_ranking(ranking: Sequence[str], grades: Mapping[str, int]) -> RetrievalMetrics:
    if len(set(ranking)) != len(ranking):
        raise ValueError("A ranking cannot contain duplicate product IDs")
    cutoff = 10
    ranked_grades = [grades.get(product_id, 0) for product_id in ranking]
    relevant_count = sum(grade > 0 for grade in grades.values())
    if relevant_count == 0:
        raise ValueError("Each evaluated query must have at least one relevant product")
    ideal_dcg = _dcg(sorted(grades.values(), reverse=True), cutoff)
    return RetrievalMetrics(
        recall_at_10=sum(grade > 0 for grade in ranked_grades[:cutoff]) / relevant_count,
        ndcg_at_10=_dcg(ranked_grades, cutoff) / ideal_dcg,
        mrr=next((1 / rank for rank, grade in enumerate(ranked_grades, 1) if grade > 0), 0.0),
    )


def macro_average(metrics: Sequence[RetrievalMetrics]) -> RetrievalMetrics:
    return RetrievalMetrics(
        recall_at_10=mean(value.recall_at_10 for value in metrics),
        ndcg_at_10=mean(value.ndcg_at_10 for value in metrics),
        mrr=mean(value.mrr for value in metrics),
    )
