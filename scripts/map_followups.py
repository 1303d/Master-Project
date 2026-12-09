"""Map follow-ups, reporting only (2026-12-05). Free, local. Changes no rule, threshold or IWA mapping.

  python scripts/map_stability.py && python scripts/map_followups.py

1. Shown vs evaluated: per role x IWA group unit of reports/integration/map_stability_units.csv:
   displayed  = the group passes the 0.25 "common" cut-off on the role page (role_group_stats, seniority "all");
   in_list    = in the default /roles/{id}/tasks list (top 25 by share);
   skills_on_page = displayed and its "Needed for your tasks" list (serving rules) is not empty.
   Displayed-only medians are secondary; the 0.70 bar applies to the full set.
2. Out-of-domain IWAs, by the O*NET hierarchy (no keywords): an IWA's DWAs -> O*NET task statements -> occupations
   (Tasks to DWAs.txt). The IWA is "clearly unrelated" when ALL linked occupations sit in unrelated SOC major groups:
   29/31 healthcare, 33 protective service, 35 food, 37 building and grounds, 39 personal care, 45 farming/fishing/
   forestry, 47 construction/extraction, 49 installation/maintenance/repair, 51 production, 53 transportation,
   55 military. (Rule fixed before looking at results.) Committed CSV: no task wording (repo rule); example wordings go
   to the gitignored data/processed/tasks_v1/iwa_out_of_domain_examples.csv.
3. Demo roles: postings, displayed groups, displayed-only stability, out-of-domain displayed groups, title misses.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import rules  # noqa: E402

OUT = ROOT / "reports/integration"
DATA = ROOT / "data/processed/tasks_v1"
ONET = ROOT / "data/external/onet/31.0"
UNRELATED_SOC = {"29", "31", "33", "35", "37", "39", "45", "47", "49", "51", "53", "55"}
LIST_LIMIT, BAR = 25, 0.70


def displayed_flags(con, cfg):
    rgs = pd.read_sql("select role_group, iwa_id, share, also_common from role_group_stats where seniority = 'all'", con)
    rgs["share"] = rgs.share.astype(float)
    rgs = rgs.sort_values(["role_group", "share", "iwa_id"], ascending=[True, False, True])
    rgs["list_rank"] = rgs.groupby("role_group").cumcount() + 1
    rgs["displayed"] = rgs.share >= cfg["common_share"] - 1e-9
    rgs["in_list"] = rgs.list_rank <= LIST_LIMIT
    return rgs


def needed_nonempty(r, rg, iwa_ids):
    counts = r.role_skill_stats(rg, "all")
    counts = dict(zip(counts.skill_id, counts.n_found))
    n = rules.needed_for_tasks(r.role_links(rg, "all")[["iwa_id", "skill_id", "support", "lift"]],
                               r.cross_links()[["iwa_id", "skill_id", "support", "lift"]], counts, iwa_ids,
                               r.config["cross_role_min_role_postings"])
    return set(n.iwa_id)


def part1(r, con):
    units = pd.read_csv(OUT / "map_stability_units.csv")
    flags = displayed_flags(con, r.config)
    u = units.merge(flags[["role_group", "iwa_id", "share", "list_rank", "displayed", "in_list"]],
                    on=["role_group", "iwa_id"], how="left")
    u["displayed"] = u.displayed.fillna(False).astype(bool)
    u["in_list"] = u.in_list.fillna(False).astype(bool)
    has = {rg: needed_nonempty(r, rg, sorted(set(d.iwa_id))) for rg, d in u.groupby("role_group")}
    u["skills_on_page"] = u.displayed & [g in has[rg] for rg, g in zip(u.role_group, u.iwa_id)]
    u.to_csv(OUT / "map_stability_units_displayed.csv", index=False)

    def med(x):
        return {"units": int(len(x)), "median": round(float(x.mean_jaccard.median()), 4) if len(x) else None,
                "share_ge_0_70": round(float((x.mean_jaccard >= BAR).mean()), 4) if len(x) else None}

    out = {}
    for lst in ("combined", "role_level", "cross_role"):
        x = u[u.list == lst]
        out[lst] = {"all_units (bar applies)": med(x), "displayed_only (secondary)": med(x[x.displayed]),
                    "skills_on_page_only (secondary)": med(x[x.skills_on_page]),
                    "in_default_list_top25 (secondary)": med(x[x.in_list])}
    a = u[u.list == "combined"]
    least = a.sort_values(["mean_jaccard", "group_postings", "role_group", "iwa_id"]).head(10)
    out["least_stable_10"] = [{"role_group": x.role_group, "iwa": x.iwa, "mean_jaccard": round(x.mean_jaccard, 4),
                               "group_postings": int(x.group_postings), "displayed": bool(x.displayed),
                               "skills_on_page": bool(x.skills_on_page), "in_default_list": bool(x.in_list),
                               "share": None if pd.isna(x.share) else round(float(x.share), 4)}
                              for x in least.itertuples()]
    out["counts"] = {"combined_units": int(len(a)), "displayed": int(a.displayed.sum()),
                     "skills_on_page": int(a.skills_on_page.sum()), "in_default_list": int(a.in_list.sum())}
    return out, u


def part2(r, con):
    t2d = pd.read_csv(ONET / "Tasks to DWAs.txt", sep="\t", dtype=str)
    occ = pd.read_csv(ONET / "Occupation Data.txt", sep="\t", dtype=str).set_index("O*NET-SOC Code").Title
    iw = pd.read_sql("select iwa_id, iwa, gwa_id, gwa from iwas", con).set_index("iwa_id")
    from task_taxonomy import onet_map as O
    import task_taxonomy_slice as S
    dw = O.load_onet(S.ONET)["dwas"][["dwa_id", "iwa_id"]].drop_duplicates()
    t2d = t2d.merge(dw, left_on="DWA Element ID", right_on="dwa_id")
    t2d["soc_major"] = t2d["O*NET-SOC Code"].str[:2]
    by = t2d.groupby("iwa_id")
    info = pd.DataFrame({"n_occupations": by["O*NET-SOC Code"].nunique(),
                         "soc_majors": by.soc_major.agg(lambda s: ",".join(sorted(set(s)))),
                         "all_unrelated": by.soc_major.agg(lambda s: set(s) <= UNRELATED_SOC),
                         "example_occupations": by["O*NET-SOC Code"].agg(
                             lambda s: "; ".join(occ.get(c, c) for c in s.value_counts().index[:3]))})
    tg = pd.read_csv(DATA / "task_groups.csv", keep_default_na=False)
    posts = pd.read_csv(DATA / "postings.csv", keep_default_na=False)
    tg = tg[tg.posting_id.isin(set(posts.posting_id)) & (tg.task_group != "")]
    cnt = tg.groupby(["role_group", "task_group"]).agg(task_mentions=("task_statement_id", "size"),
                                                       postings=("posting_id", "nunique")).reset_index()
    cnt = cnt.rename(columns={"task_group": "iwa_id"}).merge(info, left_on="iwa_id", right_index=True, how="left")
    ood = cnt[cnt.all_unrelated == True].copy()  # noqa: E712
    no_link = cnt[cnt.n_occupations.isna()]
    flags = displayed_flags(con, r.config)
    ood = ood.merge(flags[["role_group", "iwa_id", "share", "displayed", "in_list"]], on=["role_group", "iwa_id"],
                    how="left")
    ood["displayed"] = ood.displayed.fillna(False).astype(bool)
    ood["in_default_list"] = ood.in_list.fillna(False).astype(bool)
    ood["iwa"], ood["gwa"] = ood.iwa_id.map(iw.iwa), ood.iwa_id.map(iw.gwa)
    ood = ood.sort_values(["displayed", "postings", "task_mentions", "role_group"], ascending=[False, False, False, True])
    cols = ["role_group", "iwa_id", "iwa", "gwa", "task_mentions", "postings", "displayed", "in_default_list",
            "soc_majors", "example_occupations"]
    ood[cols].to_csv(OUT / "iwa_out_of_domain.csv", index=False)
    # example task wording (model-written from posting text): local, gitignored file only
    tm = pd.read_csv(DATA / "task_mentions.csv", keep_default_na=False,
                     usecols=["task_statement_id", "task"]).set_index("task_statement_id").task
    ex = tg.merge(ood[["role_group", "iwa_id"]].rename(columns={"iwa_id": "task_group"}), on=["role_group", "task_group"])
    ex = ex.sort_values("task_statement_id").drop_duplicates(["role_group", "task_group"])
    ex["example_task"] = ex.task_statement_id.map(tm)
    ex[["role_group", "task_group", "example_task"]].rename(columns={"task_group": "iwa_id"}).to_csv(
        DATA / "iwa_out_of_domain_examples.csv", index=False)
    return {"rule": "all O*NET occupations linked to the IWA's DWAs are in SOC majors " + ",".join(sorted(UNRELATED_SOC)),
            "role_iwa_pairs": int(len(ood)), "distinct_iwas": int(ood.iwa_id.nunique()),
            "task_mentions": int(ood.task_mentions.sum()), "share_of_all_task_mentions":
                round(float(ood.task_mentions.sum() / cnt.task_mentions.sum()), 4),
            "displayed_pairs": int(ood.displayed.sum()), "in_default_list_pairs": int(ood.in_default_list.sum()),
            "iwas_without_onet_task_links": int(no_link.iwa_id.nunique()),
            "per_role_pairs": ood.role_group.value_counts().to_dict(),
            "top": ood.head(15)[["role_group", "iwa", "gwa", "task_mentions", "postings", "displayed",
                                 "soc_majors"]].to_dict("records")}, ood


def part3(r, con, u, ood):
    roles = r.roles().set_index("role_group")
    misses = json.loads((OUT / "serving_checks.json").read_text(encoding="utf-8"))["titles"]["misses"]
    a = u[u.list == "combined"]
    rows = []
    for rg, x in roles.iterrows():
        d = a[(a.role_group == rg) & a.displayed]
        rows.append({"role_group": rg, "role_id": x.role_id, "postings": int(x.n_postings),
                     "displayed_groups_with_skills": int(d.skills_on_page.sum()),
                     "displayed_only_median_jaccard": round(float(d.mean_jaccard.median()), 4) if len(d) else None,
                     "all_units_median_jaccard": round(float(a[a.role_group == rg].mean_jaccard.median()), 4)
                     if (a.role_group == rg).any() else None,
                     "out_of_domain_displayed": int(ood[(ood.role_group == rg) & ood.displayed].shape[0]),
                     "title_check_misses": [m[0] for m in misses if m[1] == rg]})
    df = pd.DataFrame(rows)
    df["rank_postings"] = df.postings.rank(ascending=False, method="min").astype(int)
    df["rank_stability"] = df.displayed_only_median_jaccard.rank(ascending=False, method="min").astype("Int64")
    return df.sort_values(["rank_stability", "rank_postings"]).to_dict("records")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from app.main import repo
    r = repo()
    con = sqlite3.connect(ROOT / "data/serving/serving_v1.sqlite")
    p1, u = part1(r, con)
    p2, ood = part2(r, con)
    p3 = part3(r, con, u, ood)
    con.close()
    M = {"note": "reporting only; no rule, threshold or IWA mapping changed", "shown_vs_evaluated": p1,
         "out_of_domain": p2, "demo_roles": p3}
    (OUT / "map_followups.json").write_text(json.dumps(M, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(M, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
