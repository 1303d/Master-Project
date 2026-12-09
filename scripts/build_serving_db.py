"""Build the read-side serving database data/serving/serving_v1.sqlite (gitignored). Free, local, no API.

  python scripts/build_serving_db.py

Inputs: data/processed/tasks_v1/ (task taxonomy v1 + IWA groups), the skill pipeline outputs (read only, paths in
scripts/task_taxonomy_slice.py), skill topic membership (reports/stability/2026-11-27-membership/), O*NET 31.0.
Thresholds: config/serving_v1.yaml only (copied into the settings table with its sha256). One taxonomy_version: "v1".
Postings: the 1,988 open postings of the full task run (E14-E25 sealed and not used), for skills and tasks alike, so a
role has one n. Statistics:
  role_skill_stats        canonical skill tags + flip test (src/requirements_tags.py) per role x seniority cell with
                          the seniority fallback, plus role-level rows (seniority "all")
  role_group_stats        IWA groups per cell (task_taxonomy.full_v1.role_stats, canonical flip constants) + fallback
  role_group_skill_stats  role-specific group x skill links (task_taxonomy.role_links) + fallback
  group_skill_stats       cross-role group x skill links (data/processed/tasks_v1/group_skill_stats.csv)
Evidence quotes are masked (gold_tool.hide_contacts + company name -> "[company]", as scripts/load_supabase_v2.py).
"""
from __future__ import annotations

import hashlib, json, re, sqlite3, sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import data_paths as DP  # noqa: E402
import requirements_tags as RT  # noqa: E402
import task_taxonomy_slice as S  # noqa: E402
from task_taxonomy import families as FA, full_v1 as FV, onet_map as O, role_links as RL  # noqa: E402
from task_taxonomy.embed import MODELS, encoder  # noqa: E402

DATA = ROOT / "data/processed/tasks_v1"
OUT = ROOT / "data/serving/serving_v1.sqlite"
CONFIG = ROOT / "config/serving_v1.yaml"
MEMBERSHIP = ROOT / "reports/stability/2026-11-27-membership/skill_topic_membership.csv"
BATCH = DP.BATCH_POSTINGS                    # env TAXONOMY_DATA_ROOT (src/data_paths.py)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def norm_title(t):
    return re.sub(r"\s+", " ", str(t).strip().lower())


def skill_block(m: pd.DataFrame, pids: list[str], cut: float, min_n: int) -> pd.DataFrame:
    """Canonical tags + flip test (requirements_tags) for one set of postings."""
    n = len(pids)
    x, skills = RT.presence(m, pids)
    if not skills:
        return pd.DataFrame()
    cnt = x.sum(axis=0)
    full = RT.tags(cnt, n, cut)
    out = pd.DataFrame({"skill_id": skills, "n_postings": n, "n_found": cnt, "share": np.round(cnt / n, 4), "tag": full})
    if n >= min_n:
        rc = RT.resample_counts(x)
        flip = (RT.tags(rc, n, cut) != full[None, :]).mean(axis=0)
        out["flip_rate"], out["borderline"], out["group_size"] = np.round(flip, 4), flip >= RT.BORDERLINE_FLIP, "ok"
    else:
        out["flip_rate"], out["borderline"], out["group_size"] = np.nan, np.nan, "too_small"
    return out[out.n_found > 0]


def cells_with_fallback(posts, fn, min_n):
    """fn(posting_ids) -> rows. Role level (seniority 'all') + per cell (own rows if >= min_n else role rows)."""
    out = []
    for rg, d in posts.groupby("role_group"):
        role = fn(sorted(d.posting_id))
        out.append(role.assign(role_group=rg, seniority="all", level="role", cell_postings=len(d)))
        for sen, c in d.groupby("seniority"):
            if len(c) >= min_n:
                out.append(fn(sorted(c.posting_id)).assign(role_group=rg, seniority=sen, level="cell", cell_postings=len(c)))
            else:
                out.append(role.assign(role_group=rg, seniority=sen, level="role", cell_postings=len(c)))
    return pd.concat(out, ignore_index=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    cut, min_n = cfg["common_share"], cfg["min_postings_cell"]
    if cut != RT.CORE_CUTOFF or cfg["borderline_flip"] != RT.BORDERLINE_FLIP:
        sys.exit("STOP: config/serving_v1.yaml differs from src/requirements_tags.py")
    posts = pd.read_csv(DATA / "postings.csv", keep_default_na=False)
    posts["role_id"] = posts.role_group.map(slug)
    tasks = pd.read_csv(DATA / "tasks.csv", keep_default_na=False)
    tg = pd.read_csv(DATA / "task_groups.csv", keep_default_na=False)
    tmap = pd.read_csv(DATA / "task_onet_map.csv", keep_default_na=False)
    lk = pd.read_csv(DATA / "task_skill_links.csv", keep_default_na=False, dtype={"skill_id": str})
    gss = pd.read_csv(DATA / "group_skill_stats.csv", keep_default_na=False, dtype={"skill_id": str})
    rep = pd.read_csv(DATA / "group_representatives.csv", keep_default_na=False)
    pids = set(posts.posting_id)
    m_all = S.skill_mentions(pids)
    m_all["skill_id"] = m_all.skill_id.astype(str)
    m = m_all[["posting_id", "skill_id"]]
    db = {}

    # roles, cells, titles
    b = pd.read_csv(BATCH, usecols=["posting_id", "title", "company_name"], dtype=str, keep_default_na=False)
    b = b[b.posting_id.isin(pids)]
    db["roles"] = (posts.groupby(["role_id", "role_group", "sector"]).size().rename("n_postings").reset_index()
                   .sort_values("role_id"))
    cells = posts.groupby(["role_id", "role_group", "seniority"]).size().rename("n_postings").reset_index()
    cells["level"] = np.where(cells.n_postings >= min_n, "cell", "role")
    db["role_cells"] = cells
    t = b.merge(posts[["posting_id", "role_group"]], on="posting_id")
    t["title_norm"] = t.title.map(norm_title)
    titles = t.groupby(["title_norm", "role_group"]).size().rename("n").reset_index()
    names = pd.DataFrame({"title_norm": posts.role_group.drop_duplicates().map(norm_title),
                          "role_group": posts.role_group.drop_duplicates(), "n": 1})
    db["titles"] = pd.concat([titles, names]).groupby(["title_norm", "role_group"]).n.sum().reset_index() \
        .sort_values(["title_norm", "role_group"]).reset_index(drop=True)

    # skills + topics + evidence
    mem = pd.read_csv(MEMBERSHIP, keep_default_na=False)
    sk = m_all.drop_duplicates("skill_id")[["skill_id", "skill_name", "esco_id"]].sort_values("skill_id")
    sk = sk.merge(mem[["skill_id", "topic_id", "strength", "label"]], on="skill_id", how="left")
    sk["topic_id"] = sk.topic_id.fillna("-1")
    sk["label"] = sk.label.fillna("noise")
    db["skills"] = sk
    from load_supabase_v2 import clean_evidence
    comp = dict(zip(b.posting_id, b.company_name))
    ev = m_all.merge(posts[["posting_id", "role_group"]], on="posting_id").sort_values("statement_id")
    ev = ev[ev.evidence.str.strip() != ""]
    q1 = ev.drop_duplicates(["skill_id", "role_group"])
    q0 = ev.drop_duplicates("skill_id").assign(role_group="all")
    qq = pd.concat([q1, q0], ignore_index=True)
    qq["quote"] = [clean_evidence(e, comp.get(p, ""))[:240] for e, p in zip(qq.evidence, qq.posting_id)]
    db["skill_evidence"] = qq[["skill_id", "role_group", "quote"]]

    # statistics
    print("role_skill_stats", flush=True)
    db["role_skill_stats"] = cells_with_fallback(posts, lambda ids: skill_block(m, ids, cut, min_n), min_n)
    print("role_group_stats", flush=True)
    found = tg[tg.posting_id.isin(pids)][["posting_id", "task_group"]].rename(columns={"task_group": "iwa_id"})

    def grp(ids):
        cellp = posts[posts.posting_id.isin(ids)].assign(seniority="x", role_group="x")
        r = FV.role_stats(found, cellp, "iwa_id", line=cut, min_postings=min_n)
        return r.drop(columns=["role_group", "seniority"])
    db["role_group_stats"] = cells_with_fallback(posts, grp, min_n)
    print("role_group_skill_stats", flush=True)
    tk = tg[["task_statement_id", "posting_id", "task_group"]].rename(
        columns={"task_statement_id": "task_id", "task_group": "group_id"})
    lk2 = lk[lk.task_id.isin(tk.task_id)][["posting_id", "task_id", "skill_id", "link_type"]]
    rgs = cells_with_fallback(posts, lambda ids: RL.stats_for(ids, lk2, tk, m), min_n)
    db["role_group_skill_stats"] = rgs.rename(columns={"group_id": "iwa_id"}).assign(
        lift=lambda d: d.lift.astype(str), stable=lambda d: d.stable.astype(str))
    db["group_skill_stats"] = gss.rename(columns={"task_group": "iwa_id"})[["iwa_id", "skill_id", "support", "lift",
                                                                              "stable", "shown"]]

    # IWA names, unique tasks, representatives
    onet = O.load_onet(S.ONET)
    db["iwas"] = onet["dwas"].drop_duplicates("iwa_id")[["iwa_id", "iwa", "gwa_id", "gwa"]].sort_values("iwa_id")
    db["tasks"] = tasks[["group_id", "task", "iwa_id", "primary_role_group", "n_mentions", "n_postings"]].rename(
        columns={"task": "wording"}).sort_values("group_id")
    db["task_role_iwa"] = tmap[tmap["rank"] == 1][["group_id", "role_group", "iwa_id"]]
    db["group_representatives"] = rep.rename(columns={"task_group": "iwa_id"})[
        ["role_group", "iwa_id", "rank", "group_id", "wording", "mentions", "postings"]]

    # vectors (titles, task wordings) for the two /match endpoints
    emb = encoder(cfg["match_model"])
    tv = emb(list(db["titles"].title_norm.drop_duplicates()))
    wv = emb(list(db["tasks"].wording))
    vec = pd.DataFrame({"kind": ["title"] * len(tv) + ["task"] * len(wv),
                        "key": list(db["titles"].title_norm.drop_duplicates()) + list(db["tasks"].group_id),
                        "vec": [v.astype(np.float32).tobytes() for v in np.vstack([tv, wv])]})

    settings = {"taxonomy_version": cfg["taxonomy_version"], "provenance": "real_pipeline",
                "config_sha256": sha(CONFIG), "config": json.dumps(cfg, sort_keys=True),
                "model": json.dumps({"id": MODELS[cfg["match_model"]][0], "revision": MODELS[cfg["match_model"]][1]}),
                "open_postings": str(len(posts)),
                "inputs": json.dumps({f: sha(DATA / f) for f in ("postings.csv", "tasks.csv", "task_groups.csv",
                                                                   "task_onet_map.csv", "task_skill_links.csv",
                                                                   "group_skill_stats.csv", "group_representatives.csv")},
                                     sort_keys=True)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    c = sqlite3.connect(tmp)
    try:
        pd.DataFrame(sorted(settings.items()), columns=["key", "value"]).to_sql("settings", c, index=False)
        for k, v in db.items():
            v.to_sql(k, c, index=False)
        vec.to_sql("vectors", c, index=False)
        for ix in ("role_skill_stats(role_group, seniority)", "role_group_stats(role_group, seniority)",
                   "role_group_skill_stats(role_group, seniority, iwa_id)", "group_skill_stats(iwa_id)",
                   "group_representatives(role_group, iwa_id)", "skill_evidence(skill_id, role_group)",
                   "skills(skill_id)", "task_role_iwa(group_id, role_group)"):
            c.execute(f"create index ix_{ix.split('(')[0]} on {ix}")
        c.commit()
    finally:
        c.close()                                    # Windows: the file must be closed before the rename
    tmp.replace(OUT)
    print(json.dumps({k: len(v) for k, v in db.items()} | {"vectors": len(vec)}, indent=1))


if __name__ == "__main__":
    main()
