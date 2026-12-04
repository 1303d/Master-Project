"""env_file: TAXONOMY_ENV_FILE wins when set; else the fixed path C:/master/.env. No secrets read here."""
import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import env_file  # noqa: E402


@pytest.fixture(autouse=True)
def _restore():
    old = env_file.ENV_FILE
    yield
    env_file.ENV_FILE = old


def _reload(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("TAXONOMY_ENV_FILE", raising=False)
    else:
        monkeypatch.setenv("TAXONOMY_ENV_FILE", value)
    return importlib.reload(env_file)


def test_env_var_wins(monkeypatch, tmp_path):
    f = tmp_path / "x.env"
    assert _reload(monkeypatch, str(f)).ENV_FILE == f


def test_fallback_is_repo_env(monkeypatch):
    assert _reload(monkeypatch, None).ENV_FILE == Path(r"C:\master\.env")


def test_missing_file_stops_without_printing_keys(monkeypatch, tmp_path):
    m = _reload(monkeypatch, str(tmp_path / "missing.env"))
    try:
        m.load()
        raise AssertionError("load() should stop")
    except SystemExit as e:
        assert "missing.env" in str(e)
