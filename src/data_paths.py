"""Where the local posting data lives (gitignored; never in git or the Docker image). One setting.

  env TAXONOMY_DATA_ROOT   folder that holds data/batch/ and data/processed/ of the main working copy
                           (default: C:\master, Dhanush's laptop). Tests skip with a clear reason when files are absent.
"""
from __future__ import annotations

import os
from pathlib import Path

DATA_ROOT = Path(os.getenv("TAXONOMY_DATA_ROOT", r"C:\master"))
BATCH_POSTINGS = DATA_ROOT / "data" / "batch" / "batch3s_2000.csv"                  # posting text (2,000 postings)
SKILL_RUN = DATA_ROOT / "data" / "processed" / "sprint3_batch3s_2026-11-18"         # skill pipeline outputs


def missing_reason(*paths: Path) -> str | None:
    """None when every path exists; else a skip reason that names the first missing path and the setting."""
    for p in paths:
        if not Path(p).exists():
            return (f"local posting data not on this machine: {p} (set TAXONOMY_DATA_ROOT to the folder that holds "
                    f"data/batch and data/processed)")
    return None
