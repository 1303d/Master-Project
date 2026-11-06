"""Sprint 4 review, steps 1-3: member status table, topic decisions, full-membership check. No API calls.

    py src/apply_review.py

Inputs (read only): reports/sprint4_review/final_review_decisions.csv (156 rows) and mixed_topics_final_decisions.csv
(51 topics; it wins for those topics), the frozen Sprint 4 snapshot + features, gpt-oss names
(reports/sprint4_naming/topic_names.csv), cut B (reports/sprint4_hierarchy/hierarchy_B.csv), misfits.csv.
Nothing is deleted: every (skill, original topic) touched by a decision gets one row in skill_member_review.csv.

Parsing of the free-text routing notes ("a, b -> T0123 if ...") - one sentence per route:
  target T-id, no qualifier                     -> MOVE_CONFIRMED
  conditional / candidate / if / or / provisional / context check / after / only -> DESTINATION_CANDIDATE
  candidate pool (no T-id)                      -> KNOWN_SKILL_OR_TOOL
  misfit list / held / manual review / posting check / context check (no T-id) -> MANUAL_REVIEW
  NOT_A_SKILL_CANDIDATE / EXTRACTION_ERROR(_CANDIDATE) named alone -> that status
Members of EXCLUDED_MEMBER_REVIEW_PENDING topics -> MANUAL_REVIEW (member status is Sprint 5 work).
Unseen members (step 3): cosine to own centroid vs nearest other leaf of the new leaf set (330, original centroids);
closer to another -> DESTINATION_CANDIDATE (target = nearest) else STAYS; members of topics that leave the hierarchy
-> DESTINATION_CANDIDATE (nearest leaf). "Fits name" = the member's closest topic name (bge-small, same model as the
skills) among the 330 leaf names is its own topic's name.
Outputs: reports/sprint4_review/ skill_member_review.csv, topic_decisions_applied.csv, leaf_set.csv,
membership_check.csv (all members of touched topics), parse_log.csv, step1_3_summary.json.
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RUN = "hdbscan_10_umap10_ms1_2026-10-23"
SNAP = ROOT / f"data/processed/sprint4_input_{RUN}"
FEAT = ROOT / f"data/processed/sprint4_features_{RUN}"
INDEX = ROOT / "data/processed/sprint3_full_2026-10-22/canonical_v2/embeddings/skill_index.csv"
MENTIONS = ROOT / "data/processed/sprint3_full_2026-10-22/prepared_mentions.csv"
OUT = ROOT / "reports/sprint4_review"
NAMES = ROOT / "reports/sprint4_naming/topic_names.csv"
HIER = ROOT / "reports/sprint4_hierarchy/hierarchy_B.csv"
MISFITS = ROOT / "reports/sprint4_naming/misfits.csv"
# Dhanush's answer (2026-11-06): T0282 -> "Management System Standards" (not "Quality Management Standards");
# ISO 10993 and ISO 11783 leave it as candidates (technical standards, not management systems).
T0282 = {"name": "Management System Standards", "source": "Dhanush answer 2026-11-06 (after full-member check)",
         "out": {"ISO 10993": "T0116", "ISO 11783": "T0343"}}
OUT_ACTIONS = {"REMOVE_FROM_HIERARCHY", "REMOVE_FROM_HIERARCHY (NOT_A_SKILL)", "REMOVE_PARENT_PENDING_MEMBER_REASSIGNMENT"}
QUAL = re.compile(r"\b(conditional|candidates?|if|or|provisional|context check|after|only|check)\b", re.I)
# note wording that names several members at once -> the member strings it means
EXPAND = {
    "PICC/central/peripheral line management": ["PICC line management", "central line management",
                                                "peripheral line management"],
    "galvanized/galvannealed products": ["galvanized products", "galvannealed products"],
    "landscape/landscaping/nursery/pharmaceutical/eyewear products": [
        "landscape products", "landscaping products", "nursery products", "pharmaceutical products", "eyewear products"],
    "Rapid/Quick/fast/continuous learning": ["rapid learning", "quick learning", "fast learning", "continuous learning"],
    "flush machines": ["flush machines operation"],
    "ISO 11783": ["ISO11783"],
}
# note sentences that are about the whole topic, not a member route
INFO = re.compile(r"^(CONDITION|PENDING|Keep posting IDs|Topic exclusion|Rename pending|keep a narrower|state/federal variants|unseen ones)", re.I)
# the one generic-laws sentence (T0026): its three members are named before "name no domain"
GENERIC = re.compile(r'Generic-laws rule:\s*(.*?)\s+name no domain\s*->\s*not a skill', re.I)


def split_members(s):
    s = re.sub(r"\([^)]*\)", "", s).strip().strip(".")
    s = re.sub(r"^(STRAYS:|Strays:?|Keep)\s*", "", s, flags=re.I).strip()
    s = s.split(":")[-1] if ":" in s else s
    out = []
    for p in re.split(r",\s*", s):
        p = p.strip().strip("\"'").strip()
        if p:
            out += EXPAND.get(p, [p])
    return out


def route_status(rhs):
    r = rhs.strip()
    tids = re.findall(r"T\d{4}", r)
    low = r.lower()
    nps = "yes" if re.search(r"posting|context|check|after|if ", low) else "no"
    if "not_a_skill_candidate" in low or low.startswith("not a skill"):
        return "NOT_A_SKILL_CANDIDATE", "", "yes"
    if low.startswith("misfit list"):  # a T-id after "misfit list" is only a possible later home
        return "MANUAL_REVIEW", "", "no"
    if not tids:
        if "extraction_error" in low:
            return "EXTRACTION_ERROR_CANDIDATE", "", "yes"
        if "candidate pool" in low and "context" not in low:
            return "KNOWN_SKILL_OR_TOOL", "", "yes"
        return "MANUAL_REVIEW", "", nps
    head = re.sub(r"\((kept|preferred|2024|normalise|as software|ABAP|not |TS16949 normalised)[^)]*\)", "", r)
    if QUAL.search(head.replace(tids[0], "")) or len(tids) > 1:
        return "DESTINATION_CANDIDATE", tids[0], "yes"
    return "MOVE_CONFIRMED", tids[0], "no"


def main():
    show = pd.read_csv(INDEX, keep_default_na=False).set_index("skill_key").display_label
    mem = pd.read_csv(SNAP / "memberships.csv", keep_default_na=False)
    names = pd.read_csv(NAMES, keep_default_na=False).set_index("topic_id").name
    hb = pd.read_csv(HIER, keep_default_na=False)
    mixed = pd.read_csv(OUT / "mixed_topics_final_decisions.csv", keep_default_na=False)
    dec = pd.read_csv(OUT / "final_review_decisions.csv", keep_default_na=False)
    assert len(dec) == 156 and len(mixed) == 51

    # ---- topic decisions: mixed file wins; others from the review sheets
    tdec = dec[dec.tab == "topics"].rename(columns={"row_id": "topic_id"})
    rows, conflicts = {}, []
    for r in tdec.itertuples():
        rows[r.topic_id] = {"topic_id": r.topic_id, "action": r.final_decision.strip(), "new_name": r.final_name_or_target,
                            "routing": r.notes, "source": f"review sheet ({r.sheet}; {r.source})"}
    for r in mixed.itertuples():
        if r.topic_id in rows and rows[r.topic_id]["action"].upper() != r.final_action.upper():
            conflicts.append((r.topic_id, rows[r.topic_id]["action"], r.final_action))
        rows[r.topic_id] = {"topic_id": r.topic_id, "action": r.final_action, "new_name": r.new_name,
                            "routing": r.member_routing, "source": "mixed_topics_final_decisions"}
    rows["T0282"] = {"topic_id": "T0282", "action": "KEEP_RENAME", "new_name": T0282["name"],
                     "routing": "; ".join(f"{k} -> {v} candidate" for k, v in T0282["out"].items()),
                     "source": T0282["source"]}
    td = pd.DataFrame(rows.values()).sort_values("topic_id")

    in_before = set(hb.topic_id)
    act = td.set_index("topic_id").action
    out_t = {t for t, a in act.items() if a in OUT_ACTIONS}
    leaves = sorted((in_before - out_t) | {t for t, a in act.items() if a == "REINSTATE"})

    # ---- names: current gpt-oss name -> final name (pending renames held)
    final_name = names.copy()
    applied, held = [], []
    for r in td.itertuples():
        nn = r.new_name.strip()
        if nn and r.action.upper() not in {"EXCLUDED_MEMBER_REVIEW_PENDING"} and nn != names[r.topic_id]:
            # T0070: full-member check done (2026-11-06): 8 of 32 members are environmental (EPA permits, EPA
            # regulations, environmental permits, water treatment regulations, regulated / non-regulated waste, EPA,
            # Pasteurized Milk Ordinance), so the broader name is supported -> applied.
            applied.append((r.topic_id, names[r.topic_id], nn))
            final_name[r.topic_id] = nn
    held.append(("T0282", names["T0282"], "Quality Management Standards",
                 "not supported by full members (ISO 14001/14000, 17025, 10993, 11783); "
                 "Dhanush chose 'Management System Standards' instead (applied)"))

    # ---- step 1: member routes parsed from the notes
    members = mem.copy()
    members["label"] = members.skill_key.map(lambda k: show.get(k, k))
    by_topic = {t: g for t, g in members.groupby("topic_id")}
    status, log = [], []

    def find(t, name):
        g = by_topic.get(t)
        n = name.lower().replace("é", "e")
        for col in ("label", "skill_key"):
            hit = g[g[col].str.lower().str.replace("é", "e") == n]
            if len(hit):
                return hit.iloc[0].skill_key
        return None

    for r in td.itertuples():
        t = r.topic_id
        if r.action == "EXCLUDED_MEMBER_REVIEW_PENDING":
            for k in by_topic[t].skill_key:
                status.append({"skill_key": k, "original_topic": t, "decision_source": "mixed_topics_final_decisions",
                               "status": "MANUAL_REVIEW", "target_topic": "", "needs_posting_check": "yes",
                               "note": "topic excluded; member-level status pending Sprint 5", "seen_in_review": "yes"})
            continue
        text = GENERIC.sub(lambda m: m.group(1) + " -> NOT_A_SKILL_CANDIDATE (generic laws, no domain)", r.routing)
        for sent in re.split(r"(?<=[.)\"])\s+(?=[A-Z\"'0-9a-z])|;\s*", text):
            sent = sent.strip()
            if INFO.match(sent):
                log.append({"topic_id": t, "sentence": sent, "parsed": "info only"})
                continue
            if not sent or "->" not in sent and not re.match(r"(?i)keep\b", sent):
                if sent:
                    log.append({"topic_id": t, "sentence": sent, "parsed": "info only"})
                continue
            if "->" in sent:
                lhs, rhs = sent.split("->", 1)
                stt, tgt, nps = route_status(rhs)
                note = f"-> {rhs.strip()}"
            else:
                lhs, stt, tgt, nps, note = sent, "STAYS", "", "no", "kept core (review)"
                if re.match(r"(?i)keep \d+\b|all members kept", sent):
                    log.append({"topic_id": t, "sentence": sent, "parsed": "count only (members not named)"})
                    continue
            names_ = []
            for nm in split_members(lhs):  # "a and b" is one member if it exists as one, else two
                names_ += [nm] if find(t, nm) or not re.search(r"\s(and|&)\s", nm) else re.split(r"\s+(?:and|&)\s+", nm)
            for nm in names_:
                k = find(t, nm)
                if k is None:
                    log.append({"topic_id": t, "sentence": sent, "parsed": f"UNMATCHED member '{nm}'"})
                    continue
                if k in {s["skill_key"] for s in status if s["original_topic"] == t}:
                    continue
                if t == "T0282":
                    note += " (technical standard, not a management system)"
                status.append({"skill_key": k, "original_topic": t, "decision_source": r.source, "status": stt,
                               "target_topic": tgt, "needs_posting_check": nps, "note": note, "seen_in_review": "yes"})
                log.append({"topic_id": t, "sentence": sent, "parsed": f"{nm} -> {stt} {tgt}"})

    # misfit rows of the review sheets (confirmed moves)
    mf = pd.read_csv(MISFITS, keep_default_na=False)
    for r in dec[dec.tab == "misfits"].itertuples():
        hit = mf[mf.skill == r.row_id]
        assert len(hit) == 1, r.row_id
        status.append({"skill_key": hit.skill_key.iloc[0], "original_topic": hit.topic_id.iloc[0],
                       "decision_source": f"review sheet ({r.sheet} misfits; {r.source})", "status": "MOVE_CONFIRMED",
                       "target_topic": r.final_name_or_target, "needs_posting_check": "no",
                       "note": "misfit review", "seen_in_review": "yes"})
    st = pd.DataFrame(status)
    st = st[~st.duplicated(["skill_key", "original_topic"], keep="last")]

    # ---- step 3: full-membership check on every touched topic
    keys = pd.read_csv(SNAP / "skills.csv", keep_default_na=False).set_index("skill_key").vector_row
    V = np.load(SNAP / "vectors.npy")
    V = V / np.linalg.norm(V, axis=1, keepdims=True)
    tid = pd.read_csv(FEAT / "topic_ids.csv").topic_id.tolist()
    C = np.load(FEAT / "topic_centroids.npy")
    C = C / np.linalg.norm(C, axis=1, keepdims=True)
    cpos = {t: i for i, t in enumerate(tid)}
    L = np.array([cpos[t] for t in leaves])
    from sentence_transformers import SentenceTransformer
    emb = SentenceTransformer("BAAI/bge-small-en-v1.5")
    NE = emb.encode([final_name[t] for t in leaves], normalize_embeddings=True)
    touched = sorted(set(td.topic_id) | set(st.original_topic))
    chk = []
    for t in touched:
        g = by_topic[t]
        v = V[keys[g.skill_key].to_numpy()]
        own = v @ C[cpos[t]]
        S = v @ C[L].T
        if t in leaves:
            S[:, leaves.index(t)] = -np.inf
        j = S.argmax(axis=1)
        sk = emb.encode(g.skill_key.tolist(), normalize_embeddings=True) @ NE.T
        best_name = [leaves[i] for i in sk.argmax(axis=1)]
        for i, row in enumerate(g.itertuples()):
            chk.append({"topic_id": t, "skill_key": row.skill_key, "label": row.label, "state": row.state,
                        "cos_own": round(float(own[i]), 4), "nearest_leaf": leaves[j[i]],
                        "nearest_leaf_name": final_name[leaves[j[i]]], "cos_nearest": round(float(S[i, j[i]]), 4),
                        "closer_to_other": bool(S[i, j[i]] > own[i]),
                        "fits_name": (best_name[i] == t) if t in leaves else None,
                        "best_name_leaf": best_name[i]})
    chk = pd.DataFrame(chk)
    seen = set(zip(st.skill_key, st.original_topic))
    chk["covered_by_decision"] = [(k, t) in seen for k, t in zip(chk.skill_key, chk.topic_id)]
    chk.to_csv(OUT / "membership_check.csv", index=False)

    add = []
    for r in chk[~chk.covered_by_decision].itertuples():
        a = act.get(r.topic_id, "")
        if a == "EXCLUDED_MEMBER_REVIEW_PENDING":
            continue
        leaving = r.topic_id not in leaves
        if r.topic_id == "T0026" and re.search(r"(state|federal)", r.label, re.I):
            add.append({"skill_key": r.skill_key, "original_topic": r.topic_id, "decision_source": "review note (T0026)",
                        "status": "MANUAL_REVIEW", "target_topic": "", "needs_posting_check": "yes",
                        "note": "state/federal variant -> manual review", "seen_in_review": "no"})
            continue
        if r.topic_id == "T0172":  # review rule: unseen -> T0202 if manufacturing, else nearest fitting topic
            c202 = float(V[keys[r.skill_key]] @ C[cpos["T0202"]])
            add.append({"skill_key": r.skill_key, "original_topic": r.topic_id, "decision_source": "full-membership check",
                        "status": "DESTINATION_CANDIDATE", "target_topic": r.nearest_leaf, "needs_posting_check": "yes",
                        "note": f"T0172 unseen; nearest {r.nearest_leaf} ({r.cos_nearest}); cos to T0202 {c202:.4f} "
                                "(T0202 if manufacturing)", "seen_in_review": "no"})
            continue
        if leaving or r.closer_to_other:
            add.append({"skill_key": r.skill_key, "original_topic": r.topic_id, "decision_source": "full-membership check",
                        "status": "DESTINATION_CANDIDATE", "target_topic": r.nearest_leaf, "needs_posting_check": "yes",
                        "note": ("topic leaves the hierarchy; " if leaving else "closer to another topic; ")
                        + f"cos own {r.cos_own} vs nearest {r.cos_nearest}", "seen_in_review": "no"})
        else:
            add.append({"skill_key": r.skill_key, "original_topic": r.topic_id, "decision_source": "full-membership check",
                        "status": "STAYS", "target_topic": "", "needs_posting_check": "no",
                        "note": f"cos own {r.cos_own} vs nearest {r.cos_nearest}", "seen_in_review": "no"})
    st = pd.concat([st, pd.DataFrame(add)], ignore_index=True)

    # posting ids per skill (nothing is lost)
    men = pd.read_csv(MENTIONS, usecols=["posting_id", "skill_key"]).drop_duplicates()
    pid = men[men.skill_key.isin(st.skill_key)].groupby("skill_key").posting_id.apply(lambda s: "; ".join(sorted(s)))
    st.insert(0, "skill", st.skill_key.map(lambda k: show.get(k, k)))
    st["membership_state"] = [mem[(mem.skill_key == k) & (mem.topic_id == t)].state.iloc[0]
                              for k, t in zip(st.skill_key, st.original_topic)]
    st["n_postings"] = st.skill_key.map(lambda k: len(pid.get(k, "").split("; ")) if k in pid else 0)
    st["posting_ids"] = st.skill_key.map(lambda k: pid.get(k, ""))
    st = st.sort_values(["original_topic", "status", "skill"])
    st.to_csv(OUT / "skill_member_review.csv", index=False)
    pd.DataFrame(log).to_csv(OUT / "parse_log.csv", index=False)

    td["name_before"] = td.topic_id.map(names)
    td["name_after"] = td.topic_id.map(final_name)
    td["in_hierarchy_before"] = td.topic_id.isin(in_before).map({True: "yes", False: "no"})
    td["in_hierarchy_after"] = td.topic_id.isin(leaves).map({True: "yes", False: "no"})
    td.to_csv(OUT / "topic_decisions_applied.csv", index=False)
    pd.DataFrame({"topic_id": leaves, "name": [final_name[t] for t in leaves]}).to_csv(OUT / "leaf_set.csv", index=False)
    summary = {"leaves_before": len(in_before), "leaves_after": len(leaves), "removed": sorted(out_t & in_before),
               "reinstated": sorted(set(leaves) - in_before), "renames_applied": applied, "renames_held": held,
               "conflicts_mixed_vs_sheets": conflicts, "status_counts": st.status.value_counts().to_dict(),
               "unmatched": int(sum("UNMATCHED" in x["parsed"] for x in log))}
    (OUT / "step1_3_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
