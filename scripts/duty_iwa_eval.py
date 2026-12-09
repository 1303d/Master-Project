"""Duty -> IWA check fix (2026-12-05). Free, local (bge-small), no API calls. Bar stays 0.70 (scripts/serving_checks.py).

  python scripts/duty_iwa_eval.py split   # -> data/eval/duty_split.json (commit BEFORE scoring anything)
  python scripts/duty_iwa_eval.py dev     # score every candidate rule on dev only -> reports/integration/duty_rules_dev.json
  python scripts/duty_iwa_eval.py test    # frozen rule (config/serving_v1.yaml) once on test -> .../duty_rule_test.json
  python scripts/duty_iwa_eval.py baseline  # R0 once on test, reporting only (no rule change) -> .../duty_r0_test.json

Pairs: the 200 duty paraphrase pairs of scripts/serving_checks.py (duty_pairs, seed 20261206). The split is 50/50,
stratified by role group, grouped by the pair's unique task (pairs of one task stay on one side), fixed seed.
The split file holds only hashes of the pair keys (no task text).
"""
from __future__ import annotations

import hashlib, json, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]

SPLIT = ROOT / "data/eval/duty_split.json"
SPLIT_SEED = 20261207

PROTOCOL = {
    "metric": "share of pairs whose two sides get the same top-1 IWA group (bar 0.70, unchanged)",
    "leave_own_task_out": "both sides query an index without the pair's own unique task (group_id), for every rule",
    "role": "the pair's role group; a neighbour task votes with its role-specific IWA (task_role_iwa), else its "
            "primary IWA (same lookup as the current /tasks/match)",
    "rules": {
        "R0": "current rule: IWA of the single nearest task (group score = best task similarity)",
        "R1_k10": "cosine-weighted IWA vote over the 10 nearest tasks (score = sum of similarities)",
        "R1_k20": "the same over the 20 nearest tasks",
        "R2": "skipped: per-run IWA assignments are not stored (only the swap agreement in "
              "reports/task_taxonomy/tasks_v1/metrics.json, stability_onet)",
        "R3": "duty embedded directly against the O*NET IWA statements (bge-small, all IWAs in the serving DB)",
        "B_k10": "0.5 * R1_k10 vote share + 0.5 * R3 share; R3 share = cosine / sum of cosines over the 10 IWAs most "
                 "similar to the duty (others 0). Fixed 50/50, no weight search",
        "B_k20": "the same with k = 20",
    },
    "simplicity_order": ["R0", "R1_k10", "R1_k20", "R3", "B_k10", "B_k20"],
    "selection": "freeze the first rule in simplicity_order whose dev score is >= best dev score - 0.02",
    "test": "frozen rule run once on test; also top-3 hit (side a's top-1 IWA in side b's top-3) and the "
            "needed_for_tasks-only skill Jaccard, both without a bar. Under 0.70 -> stays xfail, no iteration",
}


def h(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def pair_id(p) -> str:
    return h(p["a_key"] + "\x1f" + p["b_key"])


def pairs():
    import serving_checks as SC
    ps, pool = SC.duty_pairs()
    for p in ps:
        p["pair_id"] = pair_id(p)
    return ps, pool


def make_split():
    from sklearn.model_selection import StratifiedGroupKFold
    if SPLIT.exists():
        sys.exit(f"STOP: {SPLIT} exists; the split is frozen")
    ps, pool = pairs()
    d = pd.DataFrame(ps)
    f = StratifiedGroupKFold(n_splits=2, shuffle=True, random_state=SPLIT_SEED)
    dev_idx, test_idx = next(f.split(d, d.role_group, groups=d.group_id))
    d["split"] = ""
    d.loc[dev_idx, "split"], d.loc[test_idx, "split"] = "dev", "test"
    out = {"created": "2026-12-05", "seed": SPLIT_SEED, "pairs_seed": 20261206, "pool": pool,
           "method": "sklearn 1.9.1 StratifiedGroupKFold(n_splits=2, shuffle=True, random_state=seed); fold 0 = dev, "
                     "fold 1 = test; y = role group, groups = unique task (group_id)",
           "counts": {s: int((d.split == s).sum()) for s in ("dev", "test")},
           "by_role": {rg: {s: int(((d.role_group == rg) & (d.split == s)).sum()) for s in ("dev", "test")}
                       for rg in sorted(d.role_group.unique())},
           "protocol": PROTOCOL,
           "pairs": [{"pair_id": x.pair_id, "task_id": h(x.group_id), "role_group": x.role_group, "split": x.split}
                     for x in d.itertuples()]}
    SPLIT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("counts", "by_role")}, indent=1))


def load(split: str):
    S = json.loads(SPLIT.read_text(encoding="utf-8"))
    want = {p["pair_id"] for p in S["pairs"] if p["split"] == split}
    ps, _ = pairs()
    got = [p for p in ps if p["pair_id"] in want]
    assert len(got) == len(want), "pairs changed since the split was frozen"
    return got


# ---------------------------------------------------------------- rules
class Ctx:
    def __init__(self):
        from app.main import repo, embed
        self.r, self.embed = repo(), embed
        self.keys, self.V = self.r.vectors("task")
        self.kidx = {k: i for i, k in enumerate(self.keys)}
        self.prim = self.r.tasks().set_index("group_id").iwa_id
        iw = self.r.iwas()
        self.iwa_ids = list(iw.index)
        self.IV = np.vstack([embed(t) for t in iw.iwa])


def neighbours(c: Ctx, v, exclude_gid, k):
    sim = c.V @ v
    if exclude_gid in c.kidx:
        sim[c.kidx[exclude_gid]] = -np.inf
    top = np.lexsort((np.arange(len(sim)), -sim))[:k]
    return [(c.keys[i], float(sim[i])) for i in top]


def rank(scores: dict) -> list[str]:
    return [g for g, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))]


def vote(c, v, role, gid, k):
    tri = c.r.task_role_iwa(role)
    out = {}
    for g, s in neighbours(c, v, gid, k):
        i = tri.get(g, c.prim[g])
        out[i] = out.get(i, 0.0) + s
    return out


def r0(c, v, role, gid):
    tri = c.r.task_role_iwa(role)
    out = {}
    for g, s in neighbours(c, v, gid, 20):
        out.setdefault(tri.get(g, c.prim[g]), s)  # best similarity per group
    return out


def r3(c, v):
    return dict(zip(c.iwa_ids, (c.IV @ v).tolist()))


def share(d: dict) -> dict:
    t = sum(d.values())
    return {g: s / t for g, s in d.items()} if t > 0 else d


def blend(c, v, role, gid, k):
    a = share(vote(c, v, role, gid, k))
    top = dict(sorted(r3(c, v).items(), key=lambda kv: (-kv[1], kv[0]))[:k])
    b = share({g: max(s, 0.0) for g, s in top.items()})
    return {g: 0.5 * a.get(g, 0.0) + 0.5 * b.get(g, 0.0) for g in set(a) | set(b)}


def ranked(c, rule, v, role, gid) -> list[str]:
    if rule == "R0":
        return rank(r0(c, v, role, gid))
    if rule.startswith("R1_k"):
        return rank(vote(c, v, role, gid, int(rule[4:])))
    if rule == "R3":
        return rank(r3(c, v))
    if rule.startswith("B_k"):
        return rank(blend(c, v, role, gid, int(rule[3:])))
    raise ValueError(rule)


RULES = ["R0", "R1_k10", "R1_k20", "R3", "B_k10", "B_k20"]


def score(c, rule, ps):
    same, top3, out = [], [], []
    for p in ps:
        ra = ranked(c, rule, c.embed(p["a"]), p["role_group"], p["group_id"])
        rb = ranked(c, rule, c.embed(p["b"]), p["role_group"], p["group_id"])
        same.append(ra[0] == rb[0])
        top3.append(ra[0] in rb[:3])
        out.append((ra[0], rb[0]))
    return {"pairs": len(ps), "top1_same_share": round(float(np.mean(same)), 4),
            "top3_hit": round(float(np.mean(top3)), 4)}, out


def dev():
    c = Ctx()
    ps = load("dev")
    res = {rule: score(c, rule, ps)[0] for rule in RULES}
    best = max(v["top1_same_share"] for v in res.values())
    pick = next(r for r in PROTOCOL["simplicity_order"] if r in res and res[r]["top1_same_share"] >= best - 0.02)
    M = {"split": "dev", "pairs": len(ps), "rules": res, "best": best, "selected": pick, "protocol": PROTOCOL}
    (ROOT / "reports/integration/duty_rules_dev.json").write_text(json.dumps(M, indent=1), encoding="utf-8")
    print(json.dumps(M["rules"], indent=1), "\nselected:", pick)


def test():
    import serving_checks as SC
    from fastapi.testclient import TestClient
    from app.main import app
    c = Ctx()
    cfg = c.r.config
    rule = cfg["task_match_rule"]
    out_f = ROOT / "reports/integration/duty_rule_test.json"
    if out_f.exists():
        sys.exit(f"STOP: {out_f} exists; the test set is run once")
    ps = load("test")
    m, tops = score(c, rule, ps)
    cl = TestClient(app)
    jn = []
    for p, (ta, tb) in zip(ps, tops):
        rid = SC.role_id(p["role_group"])
        (_, na), (_, nb) = SC.skill_ids(cl, rid, ta), SC.skill_ids(cl, rid, tb)
        if na or nb:
            jn.append(SC.jac(na, nb))
    M = {"split": "test", "rule": rule, "task_match_version": cfg["task_match_version"], **m,
         "threshold": SC.DUTY_MIN, "pass": m["top1_same_share"] >= SC.DUTY_MIN,
         "needed_only_mean_jaccard": round(float(np.mean(jn)), 4) if jn else None, "needed_only_pairs": len(jn)}
    out_f.write_text(json.dumps(M, indent=1), encoding="utf-8")
    print(json.dumps(M, indent=1))


def baseline():
    out_f = ROOT / "reports/integration/duty_r0_test.json"
    if out_f.exists():
        sys.exit(f"STOP: {out_f} exists; the test set is run once")
    m, _ = score(Ctx(), "R0", load("test"))
    M = {"split": "test", "rule": "R0", "purpose": "reporting only: compare with the frozen rule; no rule change", **m}
    out_f.write_text(json.dumps(M, indent=1), encoding="utf-8")
    print(json.dumps(M, indent=1))


if __name__ == "__main__":
    {"split": make_split, "dev": dev, "test": test, "baseline": baseline}[sys.argv[1]]()
