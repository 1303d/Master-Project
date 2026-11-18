"""LLM product_of edges for tool-type skills without a name-pattern edge (rules: data/eval/LOG.md, "Tool layer
reorganisation"). claude-sonnet-5-5, Batch API, cached; go if projected <= $1 at 1,500 output tokens/request; a first
chunk of 10 requests is measured before the rest is submitted.

  python scripts/product_of_llm.py --dry-run
  python scripts/product_of_llm.py

Output (local): <run>/relations_draft/product_of_llm.csv (skill_key, parent, matched_skill).
"""
import argparse, sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import llm_batch as L  # noqa: E402
from entity_resolution import norm  # noqa: E402
from final_compare import is_acronym, top2_evidence, mentions  # noqa: E402
from tool_layer import mentions as typed_mentions, tool_share  # noqa: E402

RUN = ROOT / "data/processed/sprint3_batch3s_2026-11-18"
CER, OUT = RUN / "canonical_er", RUN / "relations_draft"
PROMPT, CACHE = ROOT / "prompts/product_of_v1.txt", ROOT / "cache/anthropic/product_of"
PER_REQ, MAX_USD, OUT_GUESS, FIRST_CHUNK = 25, 1.0, 1500, 10
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {"items": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["skill_id", "parent"],
                               "properties": {"skill_id": {"type": "string"}, "parent": {"type": "string"}}}}}}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    u = pd.read_csv(CER / "unique_skills.csv", keep_default_na=False)
    links = pd.read_csv(CER / "skill_links.csv", keep_default_na=False).set_index("skill")
    share = tool_share(typed_mentions())
    rel = pd.read_csv(OUT / "skill_relations_draft.csv", keep_default_na=False)
    covered = set(rel[(rel.relation_type == "product_of") & rel.evidence_source.str.startswith("name_pattern")].source_name)
    onet = u.skill_key.map(lambda k: k in links.index and links.verdict[k] == "known_skill"
                           and links.source[k].startswith("O*NET software"))
    tool = u.skill_key.map(share) > 0.5  # tool layer definition (LOG.md: narrowed from the union with onet / acronyms)
    todo = u[tool & ~u.skill_key.isin(covered)].reset_index(drop=True)
    todo["skill_id"] = [f"S{n:05d}" for n in range(len(todo))]
    ev = top2_evidence(mentions())
    payloads = {f"p{s // PER_REQ:04d}": {"skills": [{"skill_id": r.skill_id, "name": r.display_label,
                                                      "evidence": ev.get(r.skill_key, [])}
                                                     for r in todo.iloc[s:s + PER_REQ].itertuples()]}
                for s in range(0, len(todo), PER_REQ)}
    print(f"tool-type skills {int(tool.sum())}; without a name-pattern edge {len(todo)}")

    def check(ans, pl):
        return sorted(x["skill_id"] for x in ans.get("items", [])) == sorted(x["skill_id"] for x in pl["skills"])
    args = (PROMPT.read_text(encoding="utf-8"), payloads, SCHEMA, CACHE, "product_of_v1", MAX_USD)
    res = L.run(*args, a.dry_run, check, out_guess=OUT_GUESS, limit=FIRST_CHUNK)
    if res is None:
        return
    done = [c for c, v in res.items() if v is not None]
    spent = sum(L.S.cost(L.MODEL, L.USAGE[c], batch=True) for c in done)
    total = spent + (len(res) - len(done)) * spent / max(1, len(done))
    print(f"measured: {len(done)} requests ${spent:.4f} (${spent / max(1, len(done)):.4f}/request); projected total ${total:.4f}")
    if total > MAX_USD:
        sys.exit(f"STOP: projected total ${total:.4f} is over ${MAX_USD}.")
    if len(done) < len(res):
        res = L.run(*args, False, check, out_guess=OUT_GUESS)
    got = {x["skill_id"]: x["parent"].strip() for v in res.values() if v for x in v["items"]}
    todo["parent"] = todo.skill_id.map(got).fillna("")
    by_norm = {}
    for k in u.skill_key:
        by_norm.setdefault(norm(k), k)
    todo["matched_skill"] = todo.parent.map(lambda p: "" if p.lower() in ("", "none") else by_norm.get(norm(p), ""))
    todo.loc[todo.matched_skill == todo.skill_key, "matched_skill"] = ""
    todo[["skill_key", "display_label", "parent", "matched_skill"]].to_csv(OUT / "product_of_llm.csv", index=False)
    named = todo[~todo.parent.str.lower().isin(["", "none"])]
    print(f"parents named {len(named)} of {len(todo)} ('none' {len(todo) - len(named)}); matched to a skill "
          f"{int((todo.matched_skill != '').sum())}; top parents {named.parent.value_counts().head(15).to_dict()}")


if __name__ == "__main__":
    main()
