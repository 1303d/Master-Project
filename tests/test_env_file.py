"""env_file: real environment variables first, then TAXONOMY_ENV_FILE or %USERPROFILE%\\secrets\\taxonomy.env; a file
inside a repo folder is never read. Uses fake values only; no real secret is read here."""
import importlib
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import env_file  # noqa: E402

FAKE = "ENV_FILE_TEST_VALUE"


@pytest.fixture(autouse=True)
def _restore(monkeypatch):
    monkeypatch.delenv(FAKE, raising=False)
    yield
    importlib.reload(env_file)


def _reload(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("TAXONOMY_ENV_FILE", raising=False)
    else:
        monkeypatch.setenv("TAXONOMY_ENV_FILE", str(value))
    return importlib.reload(env_file)


def test_default_is_the_user_secrets_folder_not_a_repo(monkeypatch):
    m = _reload(monkeypatch, None)
    assert m.ENV_FILE == Path(os.environ.get("USERPROFILE") or Path.home()) / "secrets" / "taxonomy.env"
    assert not m.in_repo(m.ENV_FILE)


def test_env_var_names_the_file(monkeypatch, tmp_path):
    f = tmp_path / "x.env"
    f.write_text(f"{FAKE}=from-file\n")
    m = _reload(monkeypatch, f)
    assert m.load() == f and os.environ[FAKE] == "from-file"


def test_real_environment_variables_win(monkeypatch, tmp_path):
    f = tmp_path / "x.env"
    f.write_text(f"{FAKE}=from-file\n")
    monkeypatch.setenv(FAKE, "from-env")
    _reload(monkeypatch, f).load()
    assert os.environ[FAKE] == "from-env"


def test_a_repo_folder_env_is_ignored(monkeypatch, tmp_path, capsys):
    repo = tmp_path / "some-repo"
    (repo / ".git").mkdir(parents=True)
    f = repo / ".env"
    f.write_text(f"{FAKE}=leaked\n")
    m = _reload(monkeypatch, f)
    assert m.in_repo(f) and m.load() is None
    assert FAKE not in os.environ
    err = capsys.readouterr().err
    assert "ignored" in err and "leaked" not in err
    assert m.in_repo(ROOT / ".env")                      # this repo's own folder counts too


def test_missing_values_stop_naming_only_the_variables(monkeypatch, tmp_path):
    m = _reload(monkeypatch, tmp_path / "missing.env")
    assert m.load() is None                              # no file and nothing required: fine (hosted deploy)
    with pytest.raises(SystemExit) as e:
        m.load(FAKE)
    assert FAKE in str(e.value)


def test_spaces_quotes_and_empty_values(monkeypatch, tmp_path, capsys):
    lines = [f"{FAKE}= 'quoted value' ", f'{FAKE}_B =  "dq"', f"{FAKE}_C=   plain  ", f"{FAKE}_EMPTY=", f"{FAKE}_Q=''",
             f"{FAKE}_PRESET=from-file"]
    f = tmp_path / "x.env"
    f.write_text(chr(10).join(lines) + chr(10))
    for k in ("_B", "_C", "_EMPTY", "_Q"):
        monkeypatch.delenv(FAKE + k, raising=False)
    monkeypatch.setenv(FAKE + "_PRESET", "  ")          # a blank variable in the environment counts as unset too
    m = _reload(monkeypatch, f)
    m.load()
    assert os.environ[FAKE] == "quoted value" and os.environ[FAKE + "_B"] == "dq" and os.environ[FAKE + "_C"] == "plain"
    assert FAKE + "_EMPTY" not in os.environ and FAKE + "_Q" not in os.environ
    assert os.environ[FAKE + "_PRESET"] == "from-file"
    with pytest.raises(SystemExit) as e:
        m.load(FAKE + "_EMPTY")
    assert FAKE + "_EMPTY" in str(e.value)
    out = capsys.readouterr()
    assert "quoted value" not in out.out + out.err and "plain" not in out.out + out.err


def test_only_fills_the_named_variables(monkeypatch, tmp_path):
    f = tmp_path / "x.env"
    f.write_text(f"{FAKE}=a" + chr(10) + f"{FAKE}_OTHER=b" + chr(10))
    monkeypatch.delenv(FAKE + "_OTHER", raising=False)
    _reload(monkeypatch, f).load(FAKE, only=(FAKE,))
    assert os.environ[FAKE] == "a" and FAKE + "_OTHER" not in os.environ
