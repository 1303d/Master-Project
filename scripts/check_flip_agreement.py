"""Integration check (2026-12-05): does the task-side flip code agree with the CANONICAL skill flip test
(src/requirements_tags.py, reports/stability/2026-12-03-flip/requirements_flip.csv) at the 0.25 cut-off?

  python scripts/check_flip_agreement.py reports/integration/flip_agreement.json

(1) task_side_as_produced: role-level rows of data/processed/tasks_v1/role_skill_stats_fallback.csv (1,988 open
    postings, seed 20261205, borderline = flip > 0.10). (2) task_side_now_same_postings: the task-side code with the
    canonical constants on the same 2,000 postings. Role groups with < 30 postings (contracts) have no line there.
"""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
import sys, json
sys.path[:0] = [r"C:\master-integration\src", r"C:\master-integration\scripts"]
import pandas as pd
import task_taxonomy_slice as S
from task_taxonomy import full_v1 as FV
can = pd.read_csv(r"C:\master-integration\reports\stability\2026-12-03-flip\requirements_flip.csv", keep_default_na=False)
can["core"] = can.tag == "Core"
b = pd.read_csv(r"C:\master\data\batch\batch3s_2000.csv", usecols=["posting_id", "role_group"], dtype=str)
m = S.skill_mentions(set(b.posting_id))[["posting_id", "skill_id"]]
out = {}
# (1) as produced on feature/task-taxonomy: role-level blocks of role_skill_stats_fallback.csv (1,988 open postings, seed 20261205, borderline = flip > 0.10)
old = pd.read_csv(r"C:\master-integration\data\processed\tasks_v1\role_skill_stats_fallback.csv", keep_default_na=False)
old = old[old.level == "role"].drop_duplicates(["role_group", "skill_id"])
# (2) now: task-side code on the SAME 2,000 postings with the canonical constants
new = FV.role_stats(m, b.assign(seniority="all"), "skill_id", line=0.25)
for name, x in (("task_side_as_produced", old), ("task_side_now_same_postings", new)):
    x = x[x.group_size == "ok"].copy()
    x["core"] = x.also_common.astype(str) == "True"
    x["bl"] = x.flip_rate.astype(float) >= 0.10 - 1e-12 if name.endswith("postings") else x.line_stable.astype(str) == "False"
    j = can.merge(x[["role_group", "skill_id", "share", "core", "bl"]], on=["role_group", "skill_id"], how="outer", suffixes=("_c", "_t"))
    j = j[j.role_group.isin(x.role_group.unique())]
    jc = j.dropna(subset=["core_c", "core_t"])
    cc = (jc.core_c.astype(bool)) | (jc.core_t.astype(bool))
    both = jc[jc.core_c.astype(bool) & jc.core_t.astype(bool)]
    out[name] = {"pairs_compared": len(jc), "share_equal": int((jc.share_c.astype(float).round(4) == jc.share_t.astype(float).round(4)).sum()),
                 "core_union": int(cc.sum()), "core_agree": int((jc.core_c.astype(bool) == jc.core_t.astype(bool))[cc].sum()),
                 "core_both": len(both), "borderline_agree_on_core_both": int((both.borderline.astype(str).eq("True") == both.bl.astype(bool)).sum()),
                 "canonical_core": int(can.core.sum()), "canonical_core_borderline": int((can.core & (can.borderline.astype(str) == "True")).sum()),
                 "task_core": int(x.core.sum()), "task_core_borderline": int((x.core & x.bl).sum())}
print(json.dumps(out, indent=1))
json.dump(out, open(sys.argv[1], "w"), indent=1)
