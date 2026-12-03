import argparse
import asyncio
import json
import sys

from pydantic import ValidationError

from app.algorithms.absa import ReviewEvidenceError
from app.config import Settings
from app.llm.openai_compatible import ModelCallError, configured_llm
from app.llm.review_absa import PROMPT_VERSION, extract_review_absa
from app.schemas.absa import ReviewAbsaOutput


async def run(original: str, settings: Settings) -> ReviewAbsaOutput:
    async with configured_llm(settings) as provider:
        return await extract_review_absa(
            original, provider, max_review_chars=settings.llm_max_review_chars
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract and verify ABSA from one UTF-8 review.")
    parser.add_argument("--stdin", action="store_true", required=True, help="Read the raw review")
    parser.parse_args()
    try:
        settings = Settings()
        original = sys.stdin.buffer.read(settings.llm_max_review_chars * 4 + 1).decode("utf-8")
        output = asyncio.run(run(original, settings))
    except ValidationError:
        print(json.dumps({"error": {"code": "LLM_INVALID_SETTINGS"}}), file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(json.dumps({"error": {"code": "ABSA_INVALID_REVIEW"}}), file=sys.stderr)
        return 2
    except ModelCallError as error:
        print(json.dumps({"error": {"code": error.code}}), file=sys.stderr)
        return 1
    except ReviewEvidenceError as error:
        details = {"aspect_index": error.aspect_index, "start": error.start, "end": error.end}
        print(json.dumps({"error": {"code": error.code, "details": details}}), file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "model": settings.llm_model.strip(),
                "model_version": settings.llm_model_version.strip() or None,
                "prompt_version": PROMPT_VERSION,
                **output.model_dump(mode="json"),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
