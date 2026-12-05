"""Final link rule coverage (2026-12-05): needed_for_tasks = role-level displayable pairs, then cross-role displayable
pairs for skills in >= 3 postings of the role group (app/rules.py, the same code as the API). Free, local.

  python scripts/report_link_rule.py        # -> reports/integration/link_rule_metrics.json

Coverage = per role group, the share of its top-10 IWA groups (role level, by share of postings) with >= 1 skill in
needed_for_tasks; median across the 13 role groups. Before: role-specific links only (median 0.2,
reports/task_taxonomy/tasks_v1_groups/role_links_metrics.json).
"""
import json, sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from app import rules  # noqa: E402
from app.repository import SQLiteRepository  # noqa: E402

EXAMPLES = ("attorney / counsel", "data analyst", "data engineer")


def main():
    r = SQLiteRepository()
    cfg, iw, names = r.config, r.iwas(), r.skills().skill_name
    cov, cov_role_only, ex, scope = {}, {}, [], {"role": 0, "all_roles": 0}
    for rg in sorted(r.roles().role_group):
        st = r.role_group_stats(rg, "all").sort_values(["share", "iwa_id"], ascending=[False, True])
        top = list(st.iwa_id.head(cfg["top_groups"]))
        rs = r.role_skill_stats(rg, "all")
        need = rules.needed_for_tasks(r.role_links(rg, "all")[["iwa_id", "skill_id", "support", "lift"]],
                                      r.cross_links()[["iwa_id", "skill_id", "support", "lift"]],
                                      dict(zip(rs.skill_id, rs.n_found)), top, cfg["cross_role_min_role_postings"])
        for k, v in need.link_scope.value_counts().items():
            scope[k] += int(v)
        cov[rg] = round(sum(g in set(need.iwa_id) for g in top) / len(top), 2)
        cov_role_only[rg] = round(sum(g in set(need.iwa_id[need.link_scope == "role"]) for g in top) / len(top), 2)
        if rg in EXAMPLES:
            gs = [g for g in top if g in set(need.iwa_id)][:2]
            ex.append({"role_group": rg, "groups": [{"iwa": f"{g} {iw.iwa[g]}", "skills": [
                f"{names[x.skill_id]} ({x.link_scope}, support {x.support}, lift {float(x.lift):.2f})"
                for x in need[need.iwa_id == g].head(3).itertuples()]} for g in gs]})
    s, s0 = pd.Series(cov), pd.Series(cov_role_only)
    M = {"rule": "needed_for_tasks = role-level shown pairs (link_scope role), then cross-role shown pairs for skills "
                 "in >= 3 postings of the role group (link_scope all_roles)",
         "top10_coverage_median": float(s.median()), "top10_coverage_median_role_only": float(s0.median()),
         "per_role": cov, "per_role_role_only": cov_role_only, "pairs_by_scope_on_top10": scope, "examples": ex,
         "source": "data/serving/serving_v1.sqlite (scripts/build_serving_db.py)"}
    (ROOT / "reports/integration/link_rule_metrics.json").write_text(json.dumps(M, indent=1), encoding="utf-8")
    print(json.dumps(M, indent=1))


if __name__ == "__main__":
    main()
