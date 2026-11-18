"""Sprint 4 review, steps 4-5: rebuild the 4-level hierarchy on the reviewed leaf set (330) and evaluate it.

    set ESCO_DIR=data/reference/esco_lochan & py src/rebuild_hierarchy.py [--library separate]

Needs src/apply_review.py first (reports/sprint4_review/leaf_set.csv, skill_member_review.csv).
Membership after the review (assigned members only, as before): a member reviewed by a decision stays in its topic
only if its status is STAYS or its route is a context check; MOVE_CONFIRMED members join their target; other reviewed
members leave their topic (they stay in the status table). Unseen members never move. Centroids = normalised mean of
the post-review assigned members. Tree, cuts, stability and ESCO purity: same method as src/build_hierarchy.py
(Ward on unit centroids; cuts A-D = L2/L3/L4 group counts; AMI vs full tree, mean of 5; purity minus shuffled baseline).
Cut rule (fixed in the review instructions before this run): about 40-80 L2 parents and 8-15 top-level groups.
Extra evaluation per level: ESCO coverage = share of groups with >= 1 ESCO-linked member; nearest-neighbour agreement =
share of leaves whose nearest other leaf (centroid cosine) is in the same group (random baseline = labels shuffled).
Group names: a new L3/L4 group with exactly the same leaves as an old cut B group keeps that group's name (after the
review's group renames); every other group is named with gpt-oss-120b, prompt group_naming_batch_v1 (cached).
--library separate: option 2 of step 6 (the transversal library topics leave the tree and form their own branch).
Output: reports/sprint4_review/hierarchy[_library_separate]/.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_mutual_info_score as ami

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_hierarchy as bh  # noqa: E402

ROOT = bh.ROOT
REV = ROOT / "reports/sprint4_review"
OLD_B = ROOT / "reports/sprint4_hierarchy/hierarchy_B.csv"
OLD_GROUP_NAMES = ROOT / "reports/sprint4_naming/group_names.csv"
RULE = {"L2": (40, 80), "L4": (8, 15)}
WRONG_PARENT = {"T0090": "BL3_016", "T0205": "BL3_011", "T0353": "BL3_012"}


def post_review_membership():
    mem = pd.read_csv(bh.SNAP / "memberships.csv", keep_default_na=False)
    mem = mem[mem.state == "assigned"][["skill_key", "topic_id"]]
    st = pd.read_csv(REV / "skill_member_review.csv", keep_default_na=False)
    seen = st[st.seen_in_review == "yes"]
    stay = ((seen.status == "STAYS") | seen.note.str.contains("context check", case=False)
            | seen.note.str.startswith("topic excluded"))  # excluded topics keep their members until Sprint 5
    leave = set(zip(seen.skill_key[~stay], seen.original_topic[~stay]))
    keep = [(k, t) not in leave for k, t in zip(mem.skill_key, mem.topic_id)]
    mv = seen[seen.status == "MOVE_CONFIRMED"][["skill_key", "target_topic"]].rename(columns={"target_topic": "topic_id"})
    out = pd.concat([mem[keep], mv]).drop_duplicates()
    return out, len(leave), len(mv)


def evaluate(leaves, C, labels, lk, el, esco):
    """per level: ESCO purity/baseline, coverage, NN agreement (+ baseline)."""
    S = C @ C.T
    np.fill_diagonal(S, -np.inf)
    nn = S.argmax(axis=1)
    pos = {t: i for i, t in enumerate(leaves)}
    rng = np.random.default_rng(0)
    level_of, parents, eskills = esco
    rows = []
    for lv, lab in labels.items():
        lab = np.asarray(lab)
        nn_obs = float((lab == lab[nn]).mean())
        nn_base = float(np.mean([(p == p[nn]).mean() for p in (rng.permutation(lab) for _ in range(bh.SHUFFLES))]))
        g = lab[lk.topic_id.map(pos).to_numpy()]
        cov = len(set(g)) / len(set(lab))

        def score(groups):
            by = pd.Series(lk.uri.to_numpy()).groupby(groups).apply(list).to_dict()
            return {L: el.purity(by, L, level_of, parents, eskills).purity.dropna() for L in (1, 2, 3)}

        obs = score(g)
        base = [score(rng.permutation(g)) for _ in range(bh.SHUFFLES)]
        for L in (1, 2, 3):
            b = float(np.mean([x[L].mean() for x in base]))
            rows.append({"level": lv, "groups": len(set(lab)), "esco_level": L, "groups_scored": len(obs[L]),
                         "purity": round(float(obs[L].mean()), 4), "baseline": round(b, 4),
                         "purity_minus_baseline": round(float(obs[L].mean()) - b, 4),
                         "esco_coverage": round(cov, 4), "nn_agreement": round(nn_obs, 4),
                         "nn_baseline": round(nn_base, 4)})
    return pd.DataFrame(rows)


def main():
    library_separate = "--library" in sys.argv and sys.argv[sys.argv.index("--library") + 1] == "separate"
    out = REV / ("hierarchy_library_separate" if library_separate else "hierarchy")
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / "src"))
    from sprint4_lochan import pin
    pin()
    import esco_levels as el

    leafset = pd.read_csv(REV / "leaf_set.csv", keep_default_na=False)
    names = leafset.set_index("topic_id").name
    leaves = leafset.topic_id.tolist()
    tf = pd.read_csv(bh.FEAT / "topic_features.csv", keep_default_na=False)
    transversal = sorted(set(tf.topic_id[tf.is_transversal.astype(str).str.lower() == "true"]) & set(leaves))
    branch = transversal if library_separate else []
    tree_leaves = [t for t in leaves if t not in branch]

    mem, n_leave, n_move = post_review_membership()
    skills = pd.read_csv(bh.SNAP / "skills.csv", keep_default_na=False).set_index("skill_key").vector_row
    X = np.load(bh.SNAP / "vectors.npy")
    rows_of = {t: skills[g.skill_key].to_numpy() for t, g in mem.groupby("topic_id")}
    C = bh.unit(np.stack([X[rows_of[t]].mean(axis=0) for t in tree_leaves]))
    np.save(out / "centroids_post_review.npy", bh.unit(np.stack([X[rows_of[t]].mean(axis=0) for t in leaves])))

    Z = bh.tree(C)
    full = {k: bh.cut(Z, n) for k, n in bh.CUTS.items()}

    # stability (same as build_hierarchy)
    rng0, rng1 = np.random.default_rng(0), np.random.default_rng(1)
    sk_runs, tp_runs = [], []
    for _ in range(bh.REPS):
        Cr = bh.unit(np.stack([X[rng0.choice(r, max(1, int(round(bh.FRAC * len(r)))), replace=False)].mean(axis=0)
                               for r in (rows_of[t] for t in tree_leaves)]))
        sk_runs.append(bh.tree(Cr))
        sub = np.sort(rng1.choice(len(tree_leaves), int(bh.FRAC * len(tree_leaves)), replace=False))
        tp_runs.append((sub, bh.tree(C[sub])))
    summ = []
    for k, counts in bh.CUTS.items():
        for lv, n in zip(bh.LEVELS, counts):
            lab = full[k][lv]
            sizes = np.bincount(lab)[1:]
            summ.append({"cut": k, "level": lv, "groups": int(len(sizes)), "size_min": int(sizes.min()),
                         "size_median": float(np.median(sizes)), "size_max": int(sizes.max()),
                         "singleton_groups": int((sizes == 1).sum()),
                         "ami_skill_resample": round(float(np.mean([ami(lab, bh.cut(Zr, counts)[lv]) for Zr in sk_runs])), 4),
                         "ami_topic_subset": round(float(np.mean([ami(lab[s], bh.cut(Zr, counts)[lv]) for s, Zr in tp_runs])), 4)})
    summ = pd.DataFrame(summ)
    summ.to_csv(out / "cuts_summary.csv", index=False)
    ok = [k for k in bh.CUTS if RULE["L2"][0] <= bh.CUTS[k][0] <= RULE["L2"][1] and RULE["L4"][0] <= bh.CUTS[k][2] <= RULE["L4"][1]]
    chosen = ok[0] if len(ok) == 1 else None

    # ESCO evaluation, every cut
    esco_dir = os.environ.get("ESCO_DIR")
    level_of, parents, _, eskills = el.load(esco_dir)
    ref = pd.read_csv(bh.SNAP / "reference_links.csv", keep_default_na=False)
    ref = ref[(ref.verdict == "known_skill") & ref.source.str.startswith("ESCO")].set_index("skill_key").ref_id
    lk = mem[mem.topic_id.isin(tree_leaves) & mem.skill_key.isin(ref.index)].copy()
    lk["uri"] = lk.skill_key.map(ref)
    ev = []
    for k in bh.CUTS:
        labels = {"L1 (leaves)": np.arange(len(tree_leaves)), **{lv: full[k][lv] for lv in bh.LEVELS}}
        e = evaluate(tree_leaves, C, labels, lk, el, (level_of, parents, eskills))
        e.insert(0, "cut", k)
        ev.append(e)
    ev = pd.concat(ev)
    ev.to_csv(out / "evaluation.csv", index=False)

    # chosen cut: hierarchy table + group names
    k = chosen or "B"
    h = pd.DataFrame({"topic_id": tree_leaves, **{lv: [f"{lv}_{g:03d}" for g in full[k][lv]] for lv in bh.LEVELS}})
    if branch:
        h = pd.concat([h, pd.DataFrame({"topic_id": branch, "L2": "LIB_L2", "L3": "LIB_L3", "L4": "LIB_L4"})])
    h["topic_name"] = h.topic_id.map(names)
    old = pd.read_csv(OLD_B, keep_default_na=False)
    gn = pd.read_csv(OLD_GROUP_NAMES, keep_default_na=False).set_index("group_id")
    dec = pd.read_csv(REV / "final_review_decisions.csv", keep_default_na=False)
    gren = dec[(dec.tab == "groups") & (dec.final_decision == "rename")].set_index("row_id").final_name_or_target
    old_name = {g: gren.get(g, gn.new_name[g]) for g in gn.index}
    old_sets = {(lv, frozenset(s.topic_id)): g for lv in ("L3", "L4") for g, s in old.groupby(lv)}
    groups, to_name = [], []
    for lv in ("L4", "L3"):
        for g, s in h[h[lv] != f"LIB_{lv}"].groupby(lv):
            match = old_sets.get((lv, frozenset(s.topic_id)))
            row = {"level": lv, "group_id": g, "n_topics": len(s), "old_group_id": match or "",
                   "child_topic_names": "; ".join(sorted(s.topic_name)),
                   "name": old_name[match] if match else "", "flag": gn.flag[match] if match else "",
                   "name_source": ("unchanged children: old name" + (" (review rename)" if match in gren.index else ""))
                   if match else "children changed: gpt-oss-120b"}
            if not match:
                best = max(((og, len(set(s.topic_id) & set(os_.topic_id)) / len(set(s.topic_id) | set(os_.topic_id)))
                            for og, os_ in old.groupby(lv)), key=lambda x: x[1])
                row["closest_old_group"] = f"{best[0]} ({old_name[best[0]]}, Jaccard {best[1]:.2f})"
                to_name.append({"topic_id": g, "level": lv, "n_topics": len(s),
                                "child_topic_names": sorted(s.topic_name.tolist())})
            groups.append(row)
    if branch:  # the library branch: one fixed group per level (Dhanush's decision, 2026-11-06)
        for lv in ("L4", "L3", "L2"):
            groups.append({"level": lv, "group_id": f"LIB_{lv}", "n_topics": len(branch), "old_group_id": "",
                           "child_topic_names": "; ".join(sorted(names[branch])), "name": "Cross-sector Skills",
                           "flag": "", "name_source": "library branch (fixed name)"})
    groups = pd.DataFrame(groups)
    if to_name:
        import sprint4_review as sr
        named = sr.name_items(to_name)
        for x in named:
            i = groups.index[groups.group_id == x["topic_id"]][0]
            groups.loc[i, ["name", "flag", "reason"]] = [x["name"].strip(), x["flag"], x.get("reason", "")]
    groups.to_csv(out / "group_names.csv", index=False)
    if branch:
        # single-topic L2 groups in the domain tree
        l2 = h[h.L2 != "LIB_L2"].groupby("L2").topic_id.apply(list)
        pd.DataFrame([{"L2": g, "topic_id": ts[0], "topic_name": names[ts[0]]} for g, ts in l2.items() if len(ts) == 1]
                     ).to_csv(out / "single_topic_L2.csv", index=False)
        # library skills: keep their co-occurrence links to the domain topics
        ll = pd.read_csv(bh.SNAP / "library_links.csv", keep_default_na=False)
        ll[ll.topic_id.isin(tree_leaves)].to_csv(out / "library_links_domain.csv", index=False)
        # transversal topics that are not leaves, and why
        tv_all = set(tf.topic_id[tf.is_transversal.astype(str).str.lower() == "true"])
        td = pd.read_csv(REV / "topic_decisions_applied.csv", keep_default_na=False).set_index("topic_id")
        ex = pd.read_csv(ROOT / "reports/sprint4_hierarchy/excluded_topics.csv", keep_default_na=False).set_index("topic_id")
        allnames = pd.read_csv(ROOT / "reports/sprint4_naming/topic_names.csv", keep_default_na=False).set_index("topic_id").name
        pd.DataFrame([{"topic_id": t, "name": allnames.get(t, ""),
                       "review_action": td.action.get(t, ""),
                       "lochan_exclusion": f"{ex.validity_treatment.get(t, '')} / {ex.audit_action.get(t, '')}"
                       if t in ex.index else ""} for t in sorted(tv_all - set(leaves))]
                     ).to_csv(out / "transversal_not_in_leaves.csv", index=False)
    h = h.merge(groups[groups.level == "L3"][["group_id", "name"]].rename(columns={"group_id": "L3", "name": "L3_name"}),
                on="L3", how="left").merge(
        groups[groups.level == "L4"][["group_id", "name"]].rename(columns={"group_id": "L4", "name": "L4_name"}),
        on="L4", how="left")
    h.to_csv(out / "hierarchy.csv", index=False)

    # wrong-parent notes from the review
    wp = []
    for t, oldg in WRONG_PARENT.items():
        r = h[h.topic_id == t].iloc[0]
        old_sib = set(old.topic_id[old.L3 == oldg]) - {t}
        new_sib = set(h.topic_id[h.L3 == r.L3]) - {t}
        wp.append({"topic_id": t, "topic_name": names[t], "old_L3": f"{oldg} ({old_name[oldg]})",
                   "new_L3": f"{r.L3} ({r.L3_name})", "new_L4": f"{r.L4} ({r.L4_name})",
                   "old_siblings_still_together": f"{len(old_sib & new_sib)} of {len(old_sib)}"})
    pd.DataFrame(wp).to_csv(out / "wrong_parent_check.csv", index=False)
    info = {"leaves": len(leaves), "tree_leaves": len(tree_leaves), "library_branch_topics": len(branch),
            "transversal_in_leaves": len(transversal), "reviewed_members_leaving": n_leave,
            "confirmed_moves_joining": n_move, "cuts_meeting_rule": ok, "chosen_cut": k,
            "groups_unchanged": int((groups.old_group_id != "").sum()), "groups_renamed": len(to_name)}
    (out / "info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(json.dumps(info, indent=1))
    print(summ.to_string(index=False))
    print(ev[ev.cut == k].to_string(index=False))
    print(pd.DataFrame(wp).to_string(index=False))


if __name__ == "__main__":
    main()
