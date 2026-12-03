import argparse
import asyncio
import json
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from hashlib import sha256
from math import ceil
from pathlib import Path
from statistics import mean, median
from subprocess import check_output
from time import perf_counter
from typing import Literal

import httpx2
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, StrictBool, ValidationError

from app.algorithms.absa import ReviewEvidenceError, validate_review_absa, validate_review_evidence
from app.config import Settings
from app.llm.openai_compatible import JsonCompletionProvider, ModelCallError, configured_llm
from app.llm.review_absa import PROMPT_VERSION, request_review_absa
from app.schemas.absa import ReviewAbsaOutput, ReviewAspect
from evaluation.absa_metrics import SENTIMENT_LABELS, MatchCounts, score_extraction, score_sentiment

FIXTURES = Path(__file__).with_name("fixtures")
FIXTURE = FIXTURES / "review_absa_synthetic_v1.json"
REPLAY = FIXTURES / "review_absa_replay_v1.json"
MAX_FILE_BYTES = 10 * 1024 * 1024


class ReviewCase(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    id: str = Field(min_length=1)
    language: str = Field(min_length=1)
    review: str = Field(min_length=1)
    expected: ReviewAbsaOutput
    product_group: str | None = None


class Benchmark(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    format_version: Literal[1]
    benchmark_version: str = Field(
        min_length=1, validation_alias=AliasChoices("benchmark_version", "fixture_version")
    )
    source_kind: Literal["synthetic", "real"]
    annotation_note: str
    human_reviewed: StrictBool = False
    review_record: str | None = None
    cases: list[ReviewCase] = Field(min_length=1)


class Replay(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    format_version: Literal[1]
    replay_version: str
    source_kind: Literal["synthetic"]
    note: str
    predictions: dict[str, ReviewAbsaOutput | None]


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    latency_ms: float
    error_code: str | None
    evidence_candidates: int
    evidence_passed: int
    evidence_errors: list[dict]
    extraction: MatchCounts
    sentiment: dict[str, MatchCounts]


def _read_input(path: Path) -> tuple[bytes, str]:
    with path.open("rb") as stream:
        data = stream.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("ABSA input exceeds 10 MiB")
    return data, sha256(data).hexdigest()


def load_benchmark(path: Path) -> tuple[Benchmark, str]:
    data, digest = _read_input(path)
    benchmark = Benchmark.model_validate_json(data)
    if len({case.id for case in benchmark.cases}) != len(benchmark.cases):
        raise ValueError("ABSA case IDs must be unique")
    for case in benchmark.cases:
        if not case.review.strip():
            raise ValueError("ABSA gold reviews cannot be blank")
        validate_review_absa(case.review, case.expected)
    return benchmark, digest


def verify_reviewed_benchmark(benchmark: Benchmark) -> None:
    if not benchmark.human_reviewed or not (benchmark.review_record or "").strip():
        raise ValueError("Live ABSA evaluation requires a human review record")
    if any(not (case.product_group or "").strip() for case in benchmark.cases):
        raise ValueError("Live ABSA cases require product groups from the held-out set")


def make_replay_transport(benchmark: Benchmark, replay: Replay) -> httpx2.MockTransport:
    if benchmark.source_kind != "synthetic" or replay.predictions.keys() != {
        case.id for case in benchmark.cases
    }:
        raise ValueError("The replay must cover exactly the synthetic benchmark cases")
    by_review = {case.review: replay.predictions[case.id] for case in benchmark.cases}
    if len(by_review) != len(benchmark.cases):
        raise ValueError("Synthetic replay requires distinct source reviews")

    def respond(request: httpx2.Request) -> httpx2.Response:
        user = json.loads(request.content)["messages"][1]["content"]
        prediction = by_review[json.loads(user)["review"]]
        message = (
            {"content": prediction.model_dump_json()}
            if prediction is not None
            else {"content": None, "refusal": "synthetic refusal"}
        )
        return httpx2.Response(
            200, json={"choices": [{"finish_reason": "stop", "message": message}]}
        )

    return httpx2.MockTransport(respond)


async def evaluate_case(
    case: ReviewCase, provider: JsonCompletionProvider, max_review_chars: int
) -> CaseResult:
    started = perf_counter()
    effective: tuple[ReviewAspect, ...] = ()
    evidence_candidates = 0
    evidence_errors = []
    error_code = None
    try:
        response = await request_review_absa(
            case.review, provider, max_review_chars=max_review_chars
        )
    except ModelCallError as error:
        error_code = error.code
    else:
        evidence_candidates = len(response.aspects)
        for index, aspect in enumerate(response.aspects):
            try:
                validate_review_evidence(case.review, aspect, index)
            except ReviewEvidenceError as error:
                evidence_errors.append(
                    {
                        "code": error.code,
                        "aspect_index": index,
                        "start": error.start,
                        "end": error.end,
                    }
                )
        if evidence_errors:
            error_code = evidence_errors[0]["code"]
        else:
            effective = response.aspects
    elapsed_ms = (perf_counter() - started) * 1000
    return CaseResult(
        case_id=case.id,
        latency_ms=elapsed_ms,
        error_code=error_code,
        evidence_candidates=evidence_candidates,
        evidence_passed=evidence_candidates - len(evidence_errors),
        evidence_errors=evidence_errors,
        extraction=score_extraction(case.expected.aspects, effective),
        sentiment=score_sentiment(case.expected.aspects, effective),
    )


def summarize(results: Sequence[CaseResult]) -> dict:
    extraction = sum((case.extraction for case in results), MatchCounts())
    sentiments = {
        label: sum((case.sentiment[label] for case in results), MatchCounts())
        for label in SENTIMENT_LABELS
    }
    sentiment_f1 = [value for counts in sentiments.values() if (value := counts.f1) is not None]
    attempted = sum(case.evidence_candidates for case in results)
    passed = sum(case.evidence_passed for case in results)
    latencies = sorted(case.latency_ms for case in results)
    errors: Counter[str] = Counter()
    examples = []
    for case in results:
        code = case.error_code
        if code is None and (case.extraction.fp or case.extraction.fn):
            code = "ASPECT_OR_SPAN_DISAGREEMENT"
        if code is None and any(value.fp or value.fn for value in case.sentiment.values()):
            code = "SENTIMENT_DISAGREEMENT"
        if code is not None:
            errors[code] += 1
            if len(examples) < 10:
                examples.append({**asdict(case), "category": code})

    return {
        "review_count": len(results),
        "accepted_reviews": sum(case.error_code is None for case in results),
        "extraction_micro_f1": extraction.f1,
        "extraction_counts": asdict(extraction),
        "sentiment_macro_f1": mean(sentiment_f1) if sentiment_f1 else None,
        "sentiment_by_label": {
            label: {**asdict(counts), "f1": counts.f1} for label, counts in sentiments.items()
        },
        "evidence": {
            "passed": passed,
            "attempted": attempted,
            "pass_rate": passed / attempted if attempted else None,
        },
        "latency_ms": {
            "samples": len(latencies),
            "p50": median(latencies),
            "p95": latencies[ceil(0.95 * len(latencies)) - 1],
        },
        "error_counts": dict(errors),
        "error_examples": examples,
    }


async def evaluate(
    benchmark: Benchmark, settings: Settings, transport: httpx2.AsyncBaseTransport | None = None
) -> dict:
    async with configured_llm(settings, transport=transport) as provider:
        results = [
            await evaluate_case(case, provider, settings.llm_max_review_chars)
            for case in benchmark.cases
        ]
    return {**summarize(results), "per_review": [asdict(case) for case in results]}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Measure review ABSA scores and evidence alignment."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--fixture", action="store_true", help="Replay the fixed synthetic benchmark offline"
    )
    mode.add_argument(
        "--live", type=Path, metavar="BENCHMARK", help="Call the configured authorized endpoint"
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        benchmark_path = FIXTURE if args.fixture else args.live
        if args.output.resolve() in {benchmark_path.resolve(), FIXTURE.resolve(), REPLAY.resolve()}:
            raise ValueError("ABSA report path cannot overwrite an input")
        benchmark, digest = load_benchmark(benchmark_path)
        provenance = {}
        transport = None
        if args.fixture:
            raw_replay, replay_digest = _read_input(REPLAY)
            replay = Replay.model_validate_json(raw_replay)
            transport = make_replay_transport(benchmark, replay)
            settings = Settings(
                _env_file=None,
                llm_provider="openai_compatible",
                llm_base_url="http://127.0.0.1",
                llm_api_key="",
                llm_model="synthetic-absa-replay",
                llm_model_version=replay.replay_version,
                llm_timeout_seconds=30,
                llm_max_output_tokens=1024,
                llm_max_review_chars=12000,
                llm_max_concurrency=1,
            )
            provenance["replay_sha256"] = replay_digest
        else:
            verify_reviewed_benchmark(benchmark)
            settings = Settings()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        manifest = {
            "format_version": 1,
            **provenance,
            "mode": "fixture_replay" if args.fixture else "live",
            "benchmark_version": benchmark.benchmark_version,
            "benchmark_sha256": digest,
            "source_kind": benchmark.source_kind,
            "human_reviewed": benchmark.human_reviewed,
            "review_record": benchmark.review_record,
            "model": settings.llm_model,
            "model_version": settings.llm_model_version or None,
            "prompt_version": PROMPT_VERSION,
            "timeout_seconds": settings.llm_timeout_seconds,
            "max_output_tokens": settings.llm_max_output_tokens,
            "max_review_chars": settings.llm_max_review_chars,
            "git_commit": check_output(
                ["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent, text=True
            ).strip(),
            "working_tree_dirty": bool(
                check_output(
                    ["git", "status", "--porcelain"], cwd=Path(__file__).parent, text=True
                ).strip()
            ),
        }
        result = asyncio.run(evaluate(benchmark, settings, transport))
        args.output.write_text(
            json.dumps({"manifest": manifest, **result}, indent=2) + "\n", encoding="utf-8"
        )
    except ModelCallError as error:
        print(json.dumps({"error": error.code}), file=sys.stderr)
        return 1
    except (ValidationError, ReviewEvidenceError):
        print('{"error":"INVALID_BENCHMARK_OR_SETTINGS"}', file=sys.stderr)
        return 2
    except (OSError, ValueError) as error:
        msg = (
            str(error)
            if not isinstance(error, OSError)
            else "Unable to read or write evaluation files"
        )
        print(json.dumps({"error": msg}), file=sys.stderr)
        return 2
    print(
        json.dumps({"manifest": manifest, **{k: v for k, v in result.items() if k != "per_review"}})
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
