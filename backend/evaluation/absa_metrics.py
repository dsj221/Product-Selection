from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import get_args

from app.schemas.absa import ReviewAspect, Sentiment

SENTIMENT_LABELS = get_args(Sentiment)


@dataclass(frozen=True)
class MatchCounts:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def __add__(self, other: "MatchCounts") -> "MatchCounts":
        return MatchCounts(self.tp + other.tp, self.fp + other.fp, self.fn + other.fn)

    @property
    def f1(self) -> float | None:
        denominator = 2 * self.tp + self.fp + self.fn
        return 2 * self.tp / denominator if denominator else None


def score_extraction(
    expected: Sequence[ReviewAspect], predicted: Sequence[ReviewAspect]
) -> MatchCounts:
    gold = Counter((row.normalized_aspect, row.start, row.end) for row in expected)
    actual = Counter((row.normalized_aspect, row.start, row.end) for row in predicted)
    tp = (gold & actual).total()
    return MatchCounts(tp, actual.total() - tp, gold.total() - tp)


def score_sentiment(
    expected: Sequence[ReviewAspect], predicted: Sequence[ReviewAspect]
) -> dict[str, MatchCounts]:
    return {
        label: score_extraction(
            [row for row in expected if row.sentiment == label],
            [row for row in predicted if row.sentiment == label],
        )
        for label in SENTIMENT_LABELS
    }
