"""eval180 Task 3: compare two extraction runs on the same dev postings (no LLM judge; Dhanush reviews).

  python scripts/compare_runs.py --a data/eval/runs/v8_claude-sonnet-5-5_2026-11-15 \
                                 --b data/eval/runs/v9_claude-sonnet-5-5_2026-11-15 --name-a v8 --name-b v9

Only postings that succeeded in BOTH runs are compared (same-posting-set rule).
Outputs (posting text inside -> data/eval/review/, gitignored):
  review_<A>_vs_<B>.xlsx   one row per item found by only one run: sector, posting_id, title, item, type, evidence,
                           context (sentence around the evidence), found_in, possible_same, verdict (dropdown), note
  violations_<run>.csv     one row per rule violation (item-level checks)
Summary without posting text (-> reports/eval180/<A>_vs_<B>_summary.md, can be committed):
  agreement per sector (items, both, A only, B only, possible-same pairs) + violations per 100 postings.
Fixed lists below are written here by hand (brief Task 3), never taken from any skill library.
"""
import argparse, re
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "data" / "eval"
DEV = E / "dev_150.csv"
OUT_PRIVATE = E / "review"
OUT_REPORT = ROOT / "reports" / "eval180"

CERT_WORDS = r"\b(certified|certification|certifications|certificate|certificates|license|licence|licensed|licensure)\b"
CERT_LIST = ["comptia a+", "a+", "network+", "security+", "ccna", "ccnp", "cissp", "cism", "pmp", "itil foundation",
             "series 7", "series 63", "series 66", "bar admission", "admitted to the bar", "bar membership"]
# Allow-list (Dhanush, 2026-11-15): skills that contain a credential word but are not credentials --
# managing SSL/TLS or digital certificates, managing software licences, and license agreements (contracts).
CERT_ALLOW = r"(certificate|certificates) management|(license|licence|licensing) management|agreement"
TRAITS = ["attention to detail", "self-starter", "self starter", "team player", "detail-oriented", "detail oriented",
          "passionate", "independent", "adaptable", "analytical", "dependable"]
DUTY_WORDS = ["filing", "answering phones", "data entry", "reset passwords", "attend meetings"]
CHECKS = ["certification_leaked", "trait_leaked", "evidence_not_verbatim", "label_too_long", "duplicate",
          "generic_duty_word", "empty_posting"]


def norm(s):
    return re.sub(r"\s+", " ", str(s)).strip().lower()


QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", " ": " "})


def flat(s):
    """For the verbatim check only: case, quote style and ALL whitespace ignored (Kaggle text often glues words,
    e.g. 'likeTerraform', and uses curly apostrophes), so only real wording changes are flagged."""
    return re.sub(r"\s+", "", str(s).translate(QUOTES)).lower()


def load_run(folder):
    folder = Path(folder)
    typed = next(folder.glob("typed_*.csv"))
    status = next(folder.glob("extraction_postings_*.csv"))
    items = pd.read_csv(typed)
    st = pd.read_csv(status)
    return items, set(st.loc[st.status == "done", "posting_id"])


def context(text, evidence):
    """The sentence (or bullet line) around the evidence phrase, from the masked posting text."""
    t, ev = str(text).translate(QUOTES), norm(str(evidence).translate(QUOTES))
    one = re.sub(r"\s+", " ", t)
    i = one.lower().find(ev) if ev else -1
    if i < 0:
        return "(evidence not found in text as written; see the posting)"
    start = max(one.rfind(". ", 0, i), one.rfind("! ", 0, i), one.rfind("? ", 0, i), one.rfind("•", 0, i),
                one.rfind(":", 0, i) if i - one.rfind(":", 0, i) < 200 else -1)
    ends = [j for j in (one.find(". ", i + len(ev)), one.find("•", i + len(ev))) if j >= 0]
    end = min(ends) + 1 if ends else len(one)
    s = one[start + 1:end].strip()
    return s if len(s) <= 400 else s[:400] + " …"


def similar(a, b):
    """Near-match: same item in other words (containment, or close spelling)."""
    a, b = norm(a), norm(b)
    if a == b:
        return True
    if len(a) >= 3 and len(b) >= 3 and (a in b or b in a):
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.8


def violations(items, posts, ids, run):
    text = posts.set_index("posting_id").description.map(flat)
    sector = posts.set_index("posting_id").sector
    rows = []
    for pid in sorted(ids):
        g = items[items.posting_id == pid]
        if g.empty:
            rows.append(dict(run=run, sector=sector[pid], posting_id=pid, check="empty_posting", item="", evidence=""))
            continue
        seen = {}
        for r in g.itertuples():
            it = norm(r.skill)
            def add(check):
                rows.append(dict(run=run, sector=sector[pid], posting_id=pid, check=check, item=r.skill,
                                 evidence=r.evidence))
            cert = (re.search(CERT_WORDS, it) or it in CERT_LIST
                    or any(re.search(rf"(^|\W){re.escape(c)}($|\W)", it) for c in CERT_LIST if c != "a+"))
            if cert and not re.search(CERT_ALLOW, it):  # allow-list: skills, not credentials
                add("certification_leaked")
            if it in TRAITS:
                add("trait_leaked")
            if not flat(r.evidence) or flat(r.evidence) not in text[pid]:
                add("evidence_not_verbatim")
            if len(it.split()) > 4:
                add("label_too_long")
            if it in seen:
                add("duplicate")
            seen[it] = True
            if it in DUTY_WORDS:
                add("generic_duty_word")
    return pd.DataFrame(rows, columns=["run", "sector", "posting_id", "check", "item", "evidence"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--name-a", required=True)
    ap.add_argument("--name-b", required=True)
    ap.add_argument("--no-sheet", action="store_true", help="summary only (e.g. the noise check)")
    ap.add_argument("--note", default="", help="reviewer note added under the violation table")
    a = ap.parse_args()
    posts = pd.read_csv(DEV, encoding="utf-8-sig")
    ia, ok_a = load_run(a.a)
    ib, ok_b = load_run(a.b)
    both = ok_a & ok_b
    only_one = (ok_a | ok_b) - both
    posts = posts[posts.posting_id.isin(both)]
    ia, ib = ia[ia.posting_id.isin(both)], ib[ib.posting_id.isin(both)]
    info = posts.set_index("posting_id")
    tag = f"{a.name_a}_vs_{a.name_b}"
    OUT_PRIVATE.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.mkdir(parents=True, exist_ok=True)

    # ---- (a) difference rows ----
    diff, agree = [], []
    for pid in posts.posting_id:
        ga, gb = ia[ia.posting_id == pid], ib[ib.posting_id == pid]
        na, nb = set(ga.skill.map(norm)), set(gb.skill.map(norm))
        a_only, b_only = na - nb, nb - na
        pairs = 0
        for side, own, other, g in (("A only", a_only, b_only, ga), ("B only", b_only, a_only, gb)):
            for it in sorted(own):
                r = g[g.skill.map(norm) == it].iloc[0]
                same = [o for o in other if similar(it, o)]
                pairs += bool(same) and side == "A only"
                diff.append(dict(sector=info.sector[pid], posting_id=pid, title=info.title[pid], item=r.skill,
                                 type=r.type, evidence=r.evidence, context=context(info.description[pid], r.evidence),
                                 found_in=f"{a.name_a} only" if side == "A only" else f"{a.name_b} only",
                                 possible_same="; ".join(same), verdict="", note=""))
        agree.append(dict(sector=info.sector[pid], posting_id=pid, items_a=len(na), items_b=len(nb),
                          both=len(na & nb), a_only=len(a_only), b_only=len(b_only), possible_same_pairs=pairs))
    diff = pd.DataFrame(diff).sort_values(["sector", "posting_id", "found_in", "item"]) if diff else pd.DataFrame()
    ag = pd.DataFrame(agree)

    if not a.no_sheet and len(diff):
        wb = Workbook()
        ws = wb.active
        ws.title = "Review"
        cols = ["sector", "posting_id", "title", "item", "type", "evidence", "context", "found_in", "possible_same",
                "verdict", "note"]
        ws.append(cols)
        for r in diff[cols].itertuples(index=False):
            ws.append(list(r))
        dv = DataValidation(type="list", formula1='"correct,wrong,unsure"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"J2:J{ws.max_row}")
        for col, w in zip("ABCDEFGHIJK", [9, 15, 28, 26, 10, 34, 70, 10, 24, 10, 25]):
            ws.column_dimensions[col].width = w
        for row in ws.iter_rows():
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for c in ws[1]:
            c.font = Font(bold=True)
        ws.freeze_panes = "D2"
        ws.auto_filter.ref = ws.dimensions
        wb.save(OUT_PRIVATE / f"review_{tag}.xlsx")

    # ---- (b) violations ----
    va = violations(ia, posts, both, a.name_a)
    vb = violations(ib, posts, both, a.name_b)
    va.to_csv(OUT_PRIVATE / f"violations_{tag}_{a.name_a}.csv", index=False)
    vb.to_csv(OUT_PRIVATE / f"violations_{tag}_{a.name_b}.csv", index=False)
    n_sec = posts.groupby("sector").size()

    def per100(v):
        t = v.groupby(["check", "sector"]).size().unstack(fill_value=0).reindex(index=CHECKS, columns=n_sec.index,
                                                                               fill_value=0)
        t = (t / n_sec * 100).round(1)
        t["All"] = (v.groupby("check").size().reindex(CHECKS, fill_value=0) / len(posts) * 100).round(1)
        return t

    pa, pb = per100(va), per100(vb)
    side = pd.concat({a.name_a: pa, a.name_b: pb}, axis=1).swaplevel(axis=1).sort_index(axis=1, level=0)

    # ---- summary ----
    s = ag.groupby("sector")[["items_a", "items_b", "both", "a_only", "b_only", "possible_same_pairs"]].sum()
    s.loc["All"] = s.sum()
    s["postings"] = list(n_sec) + [len(posts)]
    s["a_only_per_posting"] = (s.a_only / s.postings).round(2)
    s["b_only_per_posting"] = (s.b_only / s.postings).round(2)
    s["agreement_jaccard"] = (s.both / (s.items_a + s.items_b - s.both)).round(3)
    s = s.rename(columns={"items_a": f"items_{a.name_a}", "items_b": f"items_{a.name_b}",
                          "a_only": f"{a.name_a}_only", "b_only": f"{a.name_b}_only",
                          "a_only_per_posting": f"{a.name_a}_only/posting", "b_only_per_posting": f"{a.name_b}_only/posting"})
    md = [f"# {a.name_a} vs {a.name_b} (eval180 dev)", "",
          f"Runs: `{Path(a.a).name}` vs `{Path(a.b).name}`. Postings compared (succeeded in both): {len(posts)}; "
          f"left out (one run failed): {len(only_one)}. Items matched case-insensitively after trimming; "
          f"`possible_same_pairs` = near-matches (containment or spelling ratio >= 0.8), for Dhanush to mark.", "",
          "## Agreement", "", s.to_markdown(), "",
          "## Rule violations per 100 postings", "", side.to_markdown(), "",
          "certification_leaked is counted after the allow-list (certificate management, license management, "
          "license agreements are skills/contracts, not credentials).", ""] + ([f"**Note:** {a.note}", ""] if a.note
                                                                                else []) + [
          f"Review sheet rows: {len(diff)} (" + ", ".join(f"{k} {v}" for k, v in
                                                         diff.groupby("sector").size().items()) + ")" if len(diff) else
          "Review sheet rows: 0"]
    out = OUT_REPORT / f"{tag}_summary.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    ag.to_csv(OUT_REPORT / f"{tag}_per_posting.csv", index=False)  # counts only, no text
    print("\n".join(md))
    print(f"\nwrote {out}" + ("" if a.no_sheet else f" and {OUT_PRIVATE / f'review_{tag}.xlsx'}"))


if __name__ == "__main__":
    main()
