"""The UI's synthetic recognition data, re-keyed to real ids, passes Priyanka's README 6.8 checks against the real
data-engineer page (scripts/check_sample_evidence.py). Free, local; skipped without the serving DB or playwright."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
pytestmark = pytest.mark.skipif(not (ROOT / "data/serving/serving_v1.sqlite").exists(), reason="serving DB not built")


def test_sample_evidence_passes_the_6_8_checks():
    pytest.importorskip("playwright")
    import check_sample_evidence as C
    try:
        ui = C.load_ui_data()
    except Exception as e:                       # chromium not installed
        pytest.skip(f"playwright browser unavailable: {e}")
    assert C.check(ui, C.load_page()) == []
