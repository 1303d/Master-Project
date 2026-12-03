"""Stage e: tasks that map to no O*NET DWA (candidates for new / emerging work). No clustering yet (2026-12-03)."""
from __future__ import annotations

import pandas as pd

from task_taxonomy.onet_map import MIN_SCORE, UNMATCHED


def unmatched(mapped: pd.DataFrame) -> pd.DataFrame:
    """Rows with dwa_id == 'unmatched', with why: below the score floor or too close to #2."""
    u = mapped[mapped.dwa_id == UNMATCHED].copy()
    u["reason"] = u.score.map(lambda s: "low_score" if s < MIN_SCORE else "small_margin")
    return u
