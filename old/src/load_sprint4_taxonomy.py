"""Load the reviewed Sprint 4 taxonomy into Supabase as taxonomy_version 'sprint4_v1' (step 7 of the review).

    py src/load_sprint4_taxonomy.py --dry-run     # build the rows, print counts, no database access
    py src/load_sprint4_taxonomy.py               # create the versioned tables if needed and load

Tables (sql/taxonomy_versions_schema.sql): taxonomy_topics, taxonomy_topic_membership, taxonomy_topic_hierarchy,
skill_member_review, taxonomy_library_links. The Sprint 3 tables (topics, skill_topics, ...) are not touched.
A reload deletes and re-inserts only rows of the same taxonomy_version.
Inputs: reports/sprint4_review/ (skill_member_review.csv, topic_decisions_applied.csv,
hierarchy_library_separate/{hierarchy.csv, group_names.csv, library_links_domain.csv}), the frozen snapshot.
Membership: post-review assigned members (src/rebuild_hierarchy.post_review_membership) + the original weak members
that were not moved out; strength = cosine to the post-review centroid.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebuild_hierarchy as rh  # noqa: E402

ROOT = rh.ROOT
REV = rh.REV
H = REV / "hierarchy_library_separate"
VERSION = "sprint4_v1"
TABLES = ["taxonomy_topics", "taxonomy_topic_membership", "taxonomy_topic_hierarchy", "skill_member_review",
          "taxonomy_library_links"]


def vec(v):
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def build():
    snap = rh.bh.SNAP
    skills = pd.read_csv(snap / "skills.csv", keep_default_na=False).set_index("skill_key").vector_row
    X = np.load(snap / "vectors.npy")
    X = X / np.linalg.norm(X, axis=1, keepdims=True)
    mem, _, _ = rh.post_review_membership()
    allm = pd.read_csv(snap / "memberships.csv", keep_default_na=False)
    st = pd.read_csv(REV / "skill_member_review.csv", keep_default_na=False)
    seen = st[st.seen_in_review == "yes"]
    stay = ((seen.status == "STAYS") | seen.note.str.contains("context check", case=False)
            | seen.note.str.startswith("topic excluded"))  # excluded topics keep their members until Sprint 5
    leave = set(zip(seen.skill_key[~stay], seen.original_topic[~stay]))
    weak = allm[(allm.state == "weak") & [(k, t) not in leave for k, t in zip(allm.skill_key, allm.topic_id)]]
    td = pd.read_csv(REV / "topic_decisions_applied.csv", keep_default_na=False).set_index("topic_id")
    names = pd.read_csv(ROOT / "reports/sprint4_naming/topic_names.csv", keep_default_na=False).set_index("topic_id")
    final = pd.read_csv(REV / "leaf_set.csv", keep_default_na=False).set_index("topic_id").name
    h = pd.read_csv(H / "hierarchy.csv", keep_default_na=False)
    g = pd.read_csv(H / "group_names.csv", keep_default_na=False)
    tf = pd.read_csv(rh.bh.FEAT / "topic_features.csv", keep_default_na=False).set_index("topic_id")

    cent = {t: X[skills[s.skill_key].to_numpy()].mean(axis=0) for t, s in mem.groupby("topic_id")}
    cent = {t: v / np.linalg.norm(v) for t, v in cent.items()}
    topics = []
    for t in names.index:
        nm = final.get(t, td.name_after.get(t, names.name[t]) if t in td.index else names.name[t])
        topics.append((VERSION, t, nm, names.reason[t], int((mem.topic_id == t).sum()),
                       vec(cent[t]) if t in cent else None, t in set(h.topic_id),
                       str(tf.is_transversal.get(t, "")).lower() == "true", td.action.get(t, "") if t in td.index else ""))
    mrows = []
    for r in mem.itertuples():
        mrows.append((VERSION, r.skill_key, r.topic_id, "assigned", float(X[skills[r.skill_key]] @ cent[r.topic_id])))
    seen_pairs = set(zip(mem.skill_key, mem.topic_id))
    for r in weak.itertuples():
        if (r.skill_key, r.topic_id) not in seen_pairs and r.topic_id in cent:
            mrows.append((VERSION, r.skill_key, r.topic_id, "weak", float(X[skills[r.skill_key]] @ cent[r.topic_id])))
    gname = g.set_index("group_id").name
    hrows = []
    for r in h.itertuples():
        hrows.append((VERSION, r.topic_id, "L1", r.topic_name, r.L2, "L2", gname.get(r.L2, "")))
    for lo, hi in (("L2", "L3"), ("L3", "L4")):
        for a, b in h[[lo, hi]].drop_duplicates().itertuples(index=False):
            hrows.append((VERSION, a, lo, gname.get(a, ""), b, hi, gname.get(b, "")))
    srows = [(VERSION, r.skill_key, r.skill, r.original_topic, r.decision_source, r.status, r.target_topic,
              r.needs_posting_check == "yes", r.note, r.seen_in_review == "yes", r.membership_state,
              int(r.n_postings), r.posting_ids) for r in st.itertuples()]
    ll = pd.read_csv(H / "library_links_domain.csv", keep_default_na=False)
    lrows = [(VERSION, r.skill_key, r.topic_id, int(r.n_postings), float(r.lift), float(r.q_value), r.strength)
             for r in ll.itertuples()]
    return {"taxonomy_topics": topics, "taxonomy_topic_membership": mrows, "taxonomy_topic_hierarchy": hrows,
            "skill_member_review": srows, "taxonomy_library_links": lrows}


COLS = {
    "taxonomy_topics": ["taxonomy_version", "topic_id", "name", "description", "size", "centroid", "in_hierarchy",
                        "is_transversal", "review_action"],
    "taxonomy_topic_membership": ["taxonomy_version", "skill_key", "topic_id", "state", "strength"],
    "taxonomy_topic_hierarchy": ["taxonomy_version", "child_id", "child_level", "child_name", "parent_id",
                                 "parent_level", "parent_name"],
    "skill_member_review": ["taxonomy_version", "skill_key", "skill", "original_topic", "decision_source", "status",
                            "target_topic", "needs_posting_check", "note", "seen_in_review", "membership_state",
                            "n_postings", "posting_ids"],
    "taxonomy_library_links": ["taxonomy_version", "skill_key", "topic_id", "n_postings", "lift", "q_value",
                               "strength"],
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    rows = build()
    for t in TABLES:
        print(f"{t:28} {len(rows[t]):>6} rows")
    if args.dry_run:
        return
    from db import connect
    from load_taxonomy import copy_rows
    with connect() as con:
        con.execute((ROOT / "sql/taxonomy_versions_schema.sql").read_text(encoding="utf-8"))
        with con.transaction():
            cur = con.cursor()
            for t in TABLES:
                cur.execute(f"delete from {t} where taxonomy_version = %s", (VERSION,))
                copy_rows(cur, t, COLS[t], rows[t])
        for t in TABLES:
            n = con.execute(f"select count(*) from {t} where taxonomy_version = %s", (VERSION,)).fetchone()[0]
            print(f"loaded {t:28} {n:>6}")


if __name__ == "__main__":
    main()
