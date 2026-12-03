"""Data-contract membership fields from membership.csv (2026-12-02). Read-only on the baseline: topic_id is never changed.

  skill_topic_membership.csv  skill_id, topic_id, strength, label (core/edge/loose), best_alt_topic, suggested_move
  topic_core.csv              topic_id, core_count, has_core

Rule fixed before running: suggested_move = best_alt_topic only if best_alt_strength >= 0.4 AND > own strength; else empty.
A suggestion is for human review; the baseline assignment stays as it is.
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
MOVE_MIN = 0.4


def build(m: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    move = (m.best_alt_strength >= MOVE_MIN) & (m.best_alt_strength > m.strength)
    stm = m[["skill_id", "topic_id", "strength", "label", "best_alt_topic"]].copy()
    stm["suggested_move"] = m.best_alt_topic.where(move, "")
    core = m[m.label == "core"].groupby("topic_id").size()
    tc = pd.DataFrame({"topic_id": sorted(m.topic_id.unique())})
    tc["core_count"] = tc.topic_id.map(core).fillna(0).astype(int)
    tc["has_core"] = tc.core_count > 0
    return stm, tc


def main():
    m = pd.read_csv(HERE / "membership.csv", keep_default_na=False)
    stm, tc = build(m)
    assert (stm.topic_id == m.topic_id).all()   # baseline untouched
    stm.to_csv(HERE / "skill_topic_membership.csv", index=False)
    tc.to_csv(HERE / "topic_core.csv", index=False)
    mv = m[stm.suggested_move != ""].sort_values(["mention_count", "skill_key"], ascending=[False, True])
    print(f"skills {len(stm)}; suggested moves {len(mv)}; topics {len(tc)}, with core {int(tc.has_core.sum())}")
    print(mv.head(20)[["display_label", "mention_count", "topic_id", "strength", "label", "best_alt_topic",
                       "best_alt_strength"]].to_string(index=False))


if __name__ == "__main__":
    main()
