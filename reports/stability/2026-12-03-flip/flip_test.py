"""Core/Optional flip test (2026-12-03): bootstrap the postings of each role group and choose the Core cut-off by the
rule fixed in src/requirements_tags.py. Offline, no API. Inputs (local, in C:\\master; nothing copied):
  data/batch/batch3s_2000.csv                           role groups (posting_id, sector, role_group)
  data/processed/sprint3_batch3s_2026-11-18/prepared_mentions.csv     posting_id, skill_key per mention
  .../canonical_er/aliases.csv + entity_resolution.csv  skill_key -> canonical_skill_id (resolved skill ID)
  .../canonical_er/unique_skills.csv                    display label
Outputs here: flip_by_cutoff.csv, requirements_flip.csv (chosen cut-off), top_borderline.csv, run.json.
"""
import hashlib, json, sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[2] / "src"))
import requirements_tags as RT  # noqa: E402

MAIN = Path(r"C:\master")
BATCH = MAIN / "data/batch/batch3s_2000.csv"
RUN = MAIN / "data/processed/sprint3_batch3s_2026-11-18"
CER = RUN / "canonical_er"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load():
    b = pd.read_csv(BATCH, usecols=["posting_id", "sector", "role_group"], keep_default_na=False)
    pm = pd.read_csv(RUN / "prepared_mentions.csv", keep_default_na=False, usecols=["posting_id", "skill_key"])
    al = pd.read_csv(CER / "aliases.csv", keep_default_na=False).set_index("skill_key").canonical_key
    er = pd.read_csv(CER / "entity_resolution.csv", keep_default_na=False).drop_duplicates("canonical_name")
    sid = er.set_index("canonical_name").canonical_skill_id
    pm["skill_id"] = pm.skill_key.map(al).map(sid)
    if pm.skill_id.isna().any():
        sys.exit(f"STOP: {int(pm.skill_id.isna().sum())} mentions without a resolved skill ID")
    u = pd.read_csv(CER / "unique_skills.csv", keep_default_na=False)
    name = pd.Series(u.display_label.values, index=u.skill_key.map(sid)).groupby(level=0).first()
    return b, pm[["posting_id", "skill_id"]], name


def main():
    b, pm, name = load()
    groups = sorted(b.role_group.unique())
    table, rows = [], {c: [] for c in RT.CANDIDATE_CUTOFFS}
    for gi, g in enumerate(groups):
        pids = list(b.posting_id[b.role_group == g])
        x, skills = RT.presence(pm, pids)
        boot = RT.resample_counts(x, seed=[RT.FLIP_SEED, gi])   # one stream per group, same for every cut-off
        for c in RT.CANDIDATE_CUTOFFS:
            full, share, flip = RT.flip_rates(x, c, boot)
            core = full == RT.CORE
            bl = flip >= RT.BORDERLINE_FLIP
            table.append({"cutoff": c, "role_group": g, "n_postings": len(pids), "core": int(core.sum()),
                          "optional": int((full == RT.OPTIONAL).sum()),
                          "borderline_core_share": round(float(bl[core].mean()), 4) if core.any() else np.nan})
            keep = (full != RT.NOT_LISTED) | (flip > 0)
            rows[c].append(pd.DataFrame({"role_group": g, "skill_id": np.array(skills)[keep],
                                         "skill_name": [name.get(s, "") for s in np.array(skills)[keep]],
                                         "tag": full[keep], "share": share[keep].round(4), "n_postings": len(pids),
                                         "flip_rate": flip[keep].round(4), "borderline": bl[keep]}))
    t = pd.DataFrame(table)
    t.to_csv(HERE / "flip_by_cutoff.csv", index=False)
    chosen, med = RT.select_cutoff(t)
    med.to_csv(HERE / "selection.csv", index=False)
    print(med.to_string(index=False))
    if chosen is None:
        sys.exit("STOP: no cut-off gives a median of >= 5 Core skills per role group")
    rf = pd.concat(rows[chosen], ignore_index=True)
    rf["tag"] = rf.tag.replace("", "not listed")
    rf.to_csv(HERE / "requirements_flip.csv", index=False)
    top = (rf.sort_values(["role_group", "flip_rate", "share"], ascending=[True, False, False])
             .groupby("role_group").head(10))
    top.to_csv(HERE / "top_borderline.csv", index=False)
    json.dump({"chosen_cutoff": chosen, "inputs_sha256": {str(p.relative_to(MAIN)): sha(p) for p in
               (BATCH, RUN / "prepared_mentions.csv", CER / "aliases.csv", CER / "entity_resolution.csv",
                CER / "unique_skills.csv")},
               "n_postings": len(b), "n_mentions": len(pm), "n_postings_with_skills": int(pm.posting_id.nunique()),
               "constants": {k: getattr(RT, k) for k in ("OPTIONAL_FLOOR", "OPTIONAL_MIN_POSTINGS", "CANDIDATE_CUTOFFS",
                                                          "FLIP_RESAMPLES", "FLIP_SEED", "BORDERLINE_FLIP",
                                                          "MIN_MEDIAN_CORE")},
               "versions": {"numpy": np.__version__, "pandas": pd.__version__}},
              open(HERE / "run.json", "w"), indent=2)
    print("chosen", chosen)


if __name__ == "__main__":
    main()
