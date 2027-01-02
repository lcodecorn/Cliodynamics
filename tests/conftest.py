import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))  # the app's modules (data_source, common) are imported by name


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def snapshot_dir() -> Path:
    """The app's data snapshot: the local clone app/data/, or the private data repository (CLIO_DATA_REPO and
    CLIO_DATA_TOKEN). Tests that need it are skipped when neither is available, except when CLIO_REQUIRE_APP_DATA=1
    (set in CI on the main branch, so a missing snapshot fails the deploy instead of being skipped)."""
    os.environ.setdefault("CLIO_DATA_SOURCE", "snapshot")
    import data_source
    try:
        return data_source._snapshot_dir()
    except FileNotFoundError as error:
        if os.environ.get("CLIO_REQUIRE_APP_DATA") == "1":
            raise
        pytest.skip(f"no app data snapshot: {error}")
