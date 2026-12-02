import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas.catalog_import import CatalogBundle
from pipelines.import_catalog import FIXTURE_PATH, load_bundle


def test_bundled_catalog_is_explicitly_synthetic() -> None:
    bundle, checksum = load_bundle(FIXTURE_PATH)

    assert bundle.dataset.source_kind == "synthetic"
    assert bundle.dataset.version == "fixture-pet-catalog-v1"
    assert len(checksum) == 64
    assert len(bundle.products) == 3
    assert len(bundle.reviews) == 4


@pytest.mark.parametrize("problem", ["missing product", "duplicate product", "duplicate review"])
def test_bundle_rejects_ambiguous_or_missing_references(problem: str) -> None:
    payload = json.loads(FIXTURE_PATH.read_bytes())
    if problem == "missing product":
        payload["reviews"][0]["product"]["marketplace"] = "unknown"
    elif problem == "duplicate product":
        payload["products"].append(payload["products"][0])
    else:
        payload["reviews"].append(payload["reviews"][1])

    with pytest.raises(ValidationError, match="duplicate|outside this bundle"):
        CatalogBundle.model_validate(payload)


def test_real_bundle_requires_source_metadata() -> None:
    payload = json.loads(FIXTURE_PATH.read_bytes())
    payload["dataset"]["source_kind"] = "real"

    with pytest.raises(ValidationError, match="require a source_url"):
        CatalogBundle.model_validate(payload)


def test_bundle_rejects_time_without_offset(tmp_path: Path) -> None:
    payload = json.loads(FIXTURE_PATH.read_bytes())
    payload["products"][0]["observed_at"] = "2025-05-03T12:34:56"
    bundle = tmp_path / "catalog.json"
    bundle.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValidationError, match="timezone"):
        load_bundle(bundle)
