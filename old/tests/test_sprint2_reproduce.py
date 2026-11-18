"""Archived Sprint 2 check (moved from tests/test_core.py on 2026-11-18): re-scores the OLD gold test split.
Permanently skipped: project rule "never use the old gold test split". Kept only as a record of the official numbers.
"""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skip(reason="uses the old gold test split (project rule: never use it)")
def test_reproduce_official_test_score():
    if not (ROOT / "data" / "processed" / "statements_qwen_qwen3.8-27b_v3.csv").exists():
        pytest.skip("extraction output not on this machine (data/processed is shared via Drive)")
    out = subprocess.run([sys.executable, str(ROOT / "src" / "evaluate.py"), "--model", "qwen/qwen3.8-27b",
                          "--tag", "v3", "--split", "test"], capture_output=True, text=True, check=True).stdout
    row = next(line for line in out.splitlines() if line.startswith("| **All**"))
    cells = [c.strip() for c in row.strip("|").split("|")]
    assert cells[1:4] == ["50", "649", "657"]          # postings, gold skills, predicted (gold after 2026-10-21 review)
    assert (cells[6], cells[9]) == ("0.66", "0.74")    # strict F1, lenient F1
