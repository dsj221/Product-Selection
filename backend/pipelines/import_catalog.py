import argparse
import asyncio
import json
import sys
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.db.repositories.catalog_import import DatasetConflict, ImportResult, import_catalog
from app.db.session import create_mysql_engine
from app.schemas.catalog_import import CatalogBundle

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "synthetic_pet_catalog.json"
MAX_BUNDLE_BYTES = 10 * 1024 * 1024


def load_bundle(path: Path) -> tuple[CatalogBundle, str]:
    with path.open("rb") as file:
        payload = file.read(MAX_BUNDLE_BYTES + 1)
    if len(payload) > MAX_BUNDLE_BYTES:
        raise ValueError("Catalog bundle exceeds the 10 MiB limit")
    return CatalogBundle.model_validate_json(payload), sha256(payload).hexdigest()


async def run_import(bundle: CatalogBundle, checksum: str) -> ImportResult:
    engine = create_mysql_engine(Settings())
    try:
        return await import_catalog(engine, bundle, checksum)
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Import one versioned catalog bundle to MySQL.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--fixture", action="store_true", help="Import the bundled synthetic data.")
    source.add_argument("--input", type=Path, help="Read a catalog JSON bundle from a local file.")
    args = parser.parse_args()

    try:
        bundle, checksum = load_bundle(FIXTURE_PATH if args.fixture else args.input)
    except OSError:
        print("Unable to read the catalog bundle.", file=sys.stderr)
        return 2
    except ValidationError as exc:
        issues = exc.errors(include_input=False, include_context=False, include_url=False)
        errors = [{"location": item["loc"], "type": item["type"]} for item in issues[:10]]
        print(f"Invalid catalog bundle. {json.dumps(errors)}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2

    try:
        result = asyncio.run(run_import(bundle, checksum))
    except DatasetConflict as exc:
        print(exc, file=sys.stderr)
        return 3
    except ValidationError:
        print("Invalid database settings. Check the MySQL environment variables.", file=sys.stderr)
        return 1
    except SQLAlchemyError as exc:
        print(
            f"MySQL import failed ({type(exc).__name__}). Verify the connection and migration.",
            file=sys.stderr,
        )
        return 1

    print(json.dumps(asdict(result)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
