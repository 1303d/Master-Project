"""Role-specific IWA group x skill links (2026-12-05). Free, local, no API.

  python scripts/role_group_skill_links.py

Per role group (level "role") and per role x seniority cell with >= 30 postings (level "role_seniority"): the
statistics of src/task_taxonomy/role_links.py. Cells with < 30 postings take their role group's rows (seniority
fallback, level = "role"). Coverage: per role group, the share of its top-10 IWA groups (by share of postings) with
>= 1 displayable skill, role-specific vs cross-role (group_skill_stats.csv).
Output: data/processed/tasks_v1/role_group_skill_stats.csv (gitignored); reports/task_taxonomy/tasks_v1_groups/
role_links_metrics.json (IDs, O*NET and skill names, numbers).
"""
from __future__ import annotations

import json, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import task_taxonomy_slice as S  # noqa: E402
from task_taxonomy import families as FA, full_v1 as FV, role_links as RL, onet_map as O  # noqa: E402

DATA = ROOT / "data/processed/tasks_v1"
REPORT = ROOT / "reports/task_taxonomy/tasks_v1_groups"
EX_SEED = 20261205


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tg = pd.read_csv(DATA / "task_groups.csv", keep_default_na=False)
    posts = pd.read_csv(DATA / "postings.csv", keep_default_na=False)
    lk = pd.read_csv(DATA / "task_skill_links.csv", keep_default_na=False, dtype={"skill_id": str})
    ments = S.skill_mentions(set(posts.posting_id))[["posting_id", "skill_id", "skill_name"]]
    ments["skill_id"] = ments.skill_id.astype(str)
    tasks = tg.rename(columns={"task_statement_id": "task_id"})[["task_id", "posting_id", "task_group"]].rename(
        columns={"task_group": "group_id"})
    lk = lk[lk.task_id.isin(tasks.task_id)][["posting_id", "task_id", "skill_id", "link_type"]]

    role_rows, cell_rows = [], []
    for rg, d in posts.groupby("role_group"):
        role_rows.append(RL.stats_for(d.posting_id, lk, tasks, ments).assign(role_group=rg, seniority="all"))
        for sen, c in d.groupby("seniority"):
            if len(c) >= FV.MIN_POSTINGS:
                cell_rows.append(RL.stats_for(c.posting_id, lk, tasks, ments).assign(role_group=rg, seniority=sen))
        print(rg, flush=True)
    role_s, cell_s = pd.concat(role_rows, ignore_index=True), pd.concat(cell_rows, ignore_index=True)
    out = FA.with_fallback(cell_s, role_s, posts, FV.MIN_POSTINGS)
    names = ments.drop_duplicates("skill_id").set_index("skill_id").skill_name
    out["skill_name"] = out.skill_id.map(names)
    cols = ["role_group", "seniority", "level", "cell_postings", "group_id", "skill_id", "skill_name", "support",
            "lift", "stable", "group_postings", "shown"]
    out[cols].rename(columns={"group_id": "task_group"}).to_csv(DATA / "role_group_skill_stats.csv", index=False)

    # coverage on each role group's top-10 IWA groups (role level)
    share = (tasks.merge(posts[["posting_id", "role_group"]], on="posting_id").groupby(["role_group", "group_id"])
             .posting_id.nunique() / posts.groupby("role_group").size()).rename("share").reset_index()
    top = {r: list(d.sort_values(["share", "group_id"], ascending=[False, True]).group_id.head(10))
           for r, d in share.groupby("role_group")}
    cov_role = RL.coverage(top, role_s[role_s.shown][["role_group", "group_id"]])
    gs = pd.read_csv(DATA / "group_skill_stats.csv", keep_default_na=False)
    cross = set(gs.task_group[gs.shown == "True"]) if gs.shown.dtype == object else set(gs.task_group[gs.shown])
    cov_cross = pd.Series({r: float(np.mean([g in cross for g in gs_])) for r, gs_ in top.items()})
    onet = O.load_onet(S.ONET)
    iwn = onet["dwas"].drop_duplicates("iwa_id").set_index("iwa_id").iwa
    # 3 example roles (largest role groups with >= 2 top groups having shown skills), 2 groups each, top-3 skills
    ex = []
    shown = role_s[role_s.shown].copy()
    shown["lift_f"] = shown.lift.astype(float)
    order = posts.role_group.value_counts().index
    for r in order:
        gsh = [g for g in top[r] if g in set(shown.group_id[shown.role_group == r])][:2]
        if len(gsh) < 2:
            continue
        ex.append({"role_group": r, "groups": [{
            "iwa": f"{g} {iwn[g]}", "skills": [f"{a} (support {b}, lift {c:.2f})" for a, b, c in
                                               shown[(shown.role_group == r) & (shown.group_id == g)]
                                               .sort_values(["support", "lift_f"], ascending=False).head(3)
                                               .pipe(lambda x: zip(x.skill_id.map(names), x.support, x.lift_f))]}
            for g in gsh]})
        if len(ex) == 3:
            break
    M = {"rule": "explicit links inside the role's postings; support >= 5, lift > 1, stable (>= 90% of 200 bootstraps "
                 "of the role's postings), group >= 5 postings in the role",
         "rows": len(out), "role_level": {"pairs": len(role_s), "shown": int(role_s.shown.sum()),
                                          "shown_per_role": role_s[role_s.shown].role_group.value_counts().to_dict()},
         "cell_level": {"cells_own_stats": int(cell_s[["role_group", "seniority"]].drop_duplicates().shape[0]),
                        "shown": int(cell_s.shown.sum())},
         "top10_coverage": {"role_specific_median": round(float(cov_role.median()), 4),
                            "cross_role_same_top10_median": round(float(cov_cross.median()), 4),
                            "cross_role_all_groups_reference": 0.2549,
                            "per_role_role_specific": cov_role.round(2).to_dict(),
                            "per_role_cross_role": cov_cross.round(2).to_dict()},
         "examples": ex}
    (REPORT / "role_links_metrics.json").write_text(json.dumps(M, indent=1), encoding="utf-8")
    print(json.dumps(M, indent=1))


if __name__ == "__main__":
    main()
