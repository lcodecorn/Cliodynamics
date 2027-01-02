"""How the app finds its data (app/data_source.py), and whether the snapshot has every table the app reads."""
import json

import pandas as pd
import pytest

import data_source


@pytest.fixture
def fake_repo(tmp_path, monkeypatch):
    """A private data repository served from a local folder, with a download counter."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "manifest.json").write_text(json.dumps({"exported_at": "2026-01-01"}))
    for name in data_source.SNAPSHOT_TABLES:
        pd.DataFrame({"x": [1]}).to_parquet(repo / f"{name}.parquet")
    calls = []

    def download(_repo, path, _ref, _token):
        calls.append(path)
        return (repo / path).read_bytes()

    monkeypatch.setattr(data_source, "_download", download)
    monkeypatch.setattr(data_source, "_setting", lambda name: {"CLIO_DATA_REPO": "owner/data"}.get(name))
    monkeypatch.setattr(data_source, "REMOTE_CACHE", tmp_path / "cache")
    return repo, calls


def test_remote_snapshot_downloads_every_table_once(fake_repo):
    _, calls = fake_repo
    data_source._remote_snapshot_dir()
    assert len(calls) == 1 + len(data_source.SNAPSHOT_TABLES)
    calls.clear()
    data_source._remote_snapshot_dir()
    assert calls == ["manifest.json"]  # manifest unchanged: nothing else downloaded


def test_remote_snapshot_fetches_a_table_missing_from_the_cache(fake_repo):
    """The error of 2026-12-27: a table added to the app after the cache was filled was never downloaded."""
    _, calls = fake_repo
    cache = data_source._remote_snapshot_dir()
    (cache / "onset_review.parquet").unlink()
    calls.clear()
    data_source._remote_snapshot_dir()
    assert calls == ["manifest.json", "onset_review.parquet"]


def test_remote_snapshot_redownloads_when_the_manifest_changes(fake_repo):
    repo, calls = fake_repo
    data_source._remote_snapshot_dir()
    (repo / "manifest.json").write_text(json.dumps({"exported_at": "2026-02-01"}))
    calls.clear()
    data_source._remote_snapshot_dir()
    assert len(calls) == 1 + len(data_source.SNAPSHOT_TABLES)


def test_snapshot_has_every_table_the_app_reads(snapshot_dir):
    manifest = json.loads((snapshot_dir / "manifest.json").read_text(encoding="utf-8"))
    for name in data_source.SNAPSHOT_TABLES:
        assert (snapshot_dir / f"{name}.parquet").exists(), f"the snapshot lacks {name}.parquet"
        assert not pd.read_parquet(snapshot_dir / f"{name}.parquet").empty, f"{name}.parquet is empty"
    missing = set(data_source.SNAPSHOT_TABLES) - set(manifest.get("tables", {}))
    assert not missing, f"tables missing from manifest.json: {missing}"


def test_panel_has_the_columns_the_app_reads(snapshot_dir):
    panel = pd.read_parquet(snapshot_dir / "panel.parquet")
    assert set(data_source.PANEL_COLUMNS) <= set(panel.columns)
