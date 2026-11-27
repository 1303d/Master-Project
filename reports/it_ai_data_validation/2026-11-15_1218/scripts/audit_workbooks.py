"""Audit the two Lightcast reference workbooks (read-only). Writes into ../ (the audit folder).

    .venv/bin/python reports/it_ai_data_validation/2026-11-15_1218/scripts/audit_workbooks.py

Outputs (audit folder):
  workbook_rows.csv          every populated Library row (EXAMPLE excluded), with original row number
  workbook_findings.csv      one row per finding (mechanical = confirmed by code; semantic = candidate for a human)
  workbook_audit.json        counts by sector x decision, Summary comparison, totals per check

Nothing in the workbooks is changed. Proposed decisions are suggestions only.
Lightcast URLs are checked for FORMAT and for agreement between the URL slug and the skill name only;
no URL is fetched, so no URL or classification is claimed to be verified.
"""
import collections
import json
import re
import sys
from pathlib import Path

import openpyxl
import pandas as pd

AUDIT = Path(__file__).resolve().parents[1]
ROOT = AUDIT.parents[2]
INPUTS = ROOT / " review_inputs"
FILES = ["lightcast_reference_library_IT.xlsx", "lightcast_reference_library_AI_Data.xlsx"]
COLS = ["sector", "skill_name", "lightcast_category", "lightcast_subcategory", "lightcast_type",
        "counts_under_our_rules", "rule", "note", "lightcast_url", "date_collected", "collected_by"]
URL_RE = re.compile(r"^https://lightcast\.io/taxonomies/skills-taxonomy/([A-Z0-9]{18,20})/([a-z0-9.-]+)$")  # Lightcast slugs keep dots
SEMANTIC = "semantic: candidate (needs human review)"
MECH = "mechanical: confirmed"

findings = []


def add(r, issue, kind, proposed="", reason="", priority="medium", check=""):
    findings.append({"filename": r["filename"], "sheet": "Library", "original_row": r["row"],
                     "skill": r["skill_name"], "current_decision": r["counts_under_our_rules"],
                     "check": check, "issue": issue, "proposed_decision": proposed, "reason": reason,
                     "review_status": kind, "priority": priority})


def norm1(s):
    """Case, spacing and hyphen/underscore differences only (keeps C, C#, C++, .NET apart)."""
    s = str(s).casefold().replace(" ", " ")
    s = re.sub(r"[-_]+", " ", s)
    return re.sub(r"\s+", " ", s).strip().rstrip(".")


def norm2(s):
    """norm1 + drops a parenthetical (usually an acronym), '&' -> 'and', strips quotes/apostrophes."""
    s = norm1(s)
    s = re.sub(r"\s*\([^)]*\)", "", s).replace("&", " and ")
    s = re.sub(r"[\"'’]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def slugify(s):
    """Lightcast-style slug as observed in the files: lower case, keeps dots, drops '+', other runs -> '-'."""
    s = str(s).casefold().replace("+", "").replace("&", "")
    return re.sub(r"[^a-z0-9.]+", "-", s).strip("-")


def load():
    rows, lists, summary = [], {}, {}
    for f in FILES:
        wb = openpyxl.load_workbook(INPUTS / f)                 # formulas
        wv = openpyxl.load_workbook(INPUTS / f, data_only=True)  # cached values (as saved by Excel)
        ws = wb["Library"]
        hdr = [c.value for c in ws[1]]
        if hdr != COLS:
            sys.exit(f"{f}: unexpected header {hdr}")
        for i, vals in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if all(v in (None, "") for v in vals):
                continue
            r = dict(zip(COLS, vals), filename=f, row=i)
            if r["sector"] == "EXAMPLE":
                continue
            rows.append(r)
        lst = wb["Lists"]
        lists[f] = {lst.cell(1, c).value: [lst.cell(rr, c).value for rr in range(2, lst.max_row + 1)
                                           if lst.cell(rr, c).value not in (None, "")]
                    for c in range(1, lst.max_column + 1)}
        lists[f]["_validations"] = [(str(dv.sqref), dv.formula1) for dv in ws.data_validations.dataValidation]
        # Summary: find header row ("counts_under_our_rules"), read cached values + formulas
        sf, sv = wb["Summary"], wv["Summary"]
        hrow = next(r for r in range(1, sf.max_row + 1) if sf.cell(r, 1).value == "counts_under_our_rules")
        sectors = [sf.cell(hrow, c).value for c in range(2, sf.max_column + 1)]
        summary[f] = {"header_row": hrow, "cells": []}
        for r in range(hrow + 1, sf.max_row + 1):
            label = sf.cell(r, 1).value
            for j, sec in enumerate(sectors, start=2):
                summary[f]["cells"].append({"row_label": label, "column": sec, "cell": sf.cell(r, j).coordinate,
                                            "formula": sf.cell(r, j).value, "cached": sv.cell(r, j).value})
    return pd.DataFrame(rows), lists, summary


def countifs_like(df, sector, col, value, wildcard=False):
    """Excel COUNTIFS semantics used by the Summary: case-insensitive; '' counts blanks; '*' = prefix match."""
    sec = df.sector.fillna("").astype(str).str.casefold() == sector.casefold()
    v = df[col].fillna("").astype(str).str.casefold()
    hit = v.str.startswith(value[:-1].casefold()) if wildcard else v == value.casefold()
    return int((sec & hit).sum())


def main():
    df, lists, summary = load()
    df["n1"], df["n2"] = df.skill_name.map(norm1), df.skill_name.map(norm2)
    out = {"files": {}, "summary_check": [], "lists": lists}

    # ---------- 1. counts by sector x decision ----------
    for f, g in df.groupby("filename"):
        out["files"][f] = {
            "populated_rows_excl_example": len(g),
            "by_sector_decision": {f"{s} | {d}": int(n) for (s, d), n in
                                   g.groupby([g.sector.fillna("<blank>"), g.counts_under_our_rules.fillna("<blank>")]).size().items()},
            "by_rule": {str(k): int(v) for k, v in g.rule.fillna("<blank>").value_counts().items()},
            "by_type": {str(k): int(v) for k, v in g.lightcast_type.fillna("<blank>").value_counts().items()},
            "url_empty": int(g.lightcast_url.isna().sum()),
            "note_empty": int(g.note.isna().sum()),
        }

    # ---------- 2. Summary totals vs underlying rows ----------
    for f, s in summary.items():
        g = df[df.filename == f]
        for c in s["cells"]:
            fm = str(c["formula"] or "")
            m = re.match(r'=COUNTIFS\(Library!\$A\$(\d+):\$A\$(\d+),"([^"]*)",Library!\$([FH])\$\d+:\$[FH]\$\d+,"([^"]*)"\)', fm)
            if not m:
                continue
            first, last, sector, colL, value = m.groups()
            col = {"F": "counts_under_our_rules", "H": "note"}[colL]
            sub = g[(g.row >= int(first)) & (g.row <= int(last))]
            recount = countifs_like(sub, sector, col, value, wildcard=value.endswith("*"))
            out["summary_check"].append({**c, "recount": recount, "match": recount == c["cached"],
                                         "range": f"rows {first}-{last}"})
        # formula ranges cover all data rows?
        maxrow = int(g.row.max())
        out["files"][f]["max_data_row"] = maxrow
        out["files"][f]["summary_range_covers_all_rows"] = maxrow <= 20000

    # ---------- 3. per-row mechanical checks ----------
    for f, g in df.groupby("filename"):
        L = lists[f]
        allowed = {"sector": L.get("sector", []), "lightcast_type": L.get("lightcast_type", []),
                   "counts_under_our_rules": L.get("counts_under_our_rules", []), "rule": L.get("rule", [])}
        val_max = max(int(re.findall(r"\d+", sq)[-1]) for sq, _ in L["_validations"]) if L["_validations"] else 0
        out["files"][f]["dropdown_validation_last_row"] = val_max
        out["files"][f]["rows_beyond_dropdowns"] = int((g.row > val_max).sum())
        for r in g.to_dict("records"):
            for col in ["skill_name", "lightcast_category", "lightcast_subcategory", "counts_under_our_rules",
                        "date_collected", "collected_by"]:
                if r[col] in (None, "") or (isinstance(r[col], float) and pd.isna(r[col])):
                    add(r, f"missing {col}", MECH, check="missing_metadata", priority="high")
            for col, ok in allowed.items():
                v = r[col]
                if isinstance(v, str) and v not in ok:
                    add(r, f"{col} value '{v}' is not in the Lists drop-down {ok}", MECH, check="invalid_dropdown_value",
                        priority="low" if col == "rule" else "high")
            name = str(r["skill_name"])
            if name != name.strip() or "  " in name or " " in name:
                add(r, "skill_name has leading/trailing/double/non-breaking spaces", MECH, check="whitespace", priority="low")
            # decision vs rule consistency (the file's own pattern: yes->blank, cert->'What does not count', depends->A)
            d, ru = r["counts_under_our_rules"], r["rule"]
            if d == "depends on context" and (not isinstance(r["note"], str) or not r["note"].strip()):
                add(r, "'depends on context' without the explanation the Read me asks for", MECH, check="missing_note", priority="high")
            if d == "no: certification" and r["lightcast_type"] != "Certification":
                add(r, f"decision 'no: certification' but lightcast_type is '{r['lightcast_type']}'", MECH, check="type_decision_conflict")
            if r["lightcast_type"] == "Certification" and d != "no: certification":
                add(r, f"lightcast_type Certification but decision '{d}'", MECH, check="type_decision_conflict", priority="high",
                    proposed="no: certification" if d == "yes" else "", reason="Certifications never count (rule 5 / table 'What does not count')")
            if d == "depends on context" and ru == "What does not count":
                add(r, "decision 'depends on context' but rule 'What does not count' (the cert rule)", MECH,
                    check="rule_decision_conflict", reason="rule and decision disagree; one of them is wrong")
            if ru in ("F", "G"):
                add(r, f"cites rule {ru}, which is still PROPOSED (rules_F_G_proposal.md), not approved policy", MECH,
                    check="cites_proposed_rule", priority="low", reason="keep the decision but mark the basis as proposed, or cite A-E")
            # URL
            url = r["lightcast_url"]
            if url in (None, "") or (isinstance(url, float) and pd.isna(url)):
                add(r, "lightcast_url empty", MECH, check="missing_url", priority="low",
                    reason="documented in Read me for plain-name pastes; the item cannot be traced to a Lightcast ID")
            else:
                m = URL_RE.match(str(url).strip())
                if not m:
                    add(r, f"lightcast_url has an unexpected format: {str(url)[:90]}", MECH, check="url_format", priority="high")
                else:
                    r["_lc_id"], r["_slug"] = m.group(1), m.group(2)
                    if re.sub(r"[-.]", "", m.group(2)) != re.sub(r"[-.]", "", slugify(name)):
                        add(r, f"URL slug '{m.group(2)}' does not match the skill name (expected about '{slugify(name)}')",
                            SEMANTIC, check="url_slug_mismatch", priority="medium",
                            reason="may be a misaligned paste or a Lightcast slug convention; open the link to check")
            df.loc[(df.filename == f) & (df.row == r["row"]), "lc_id"] = r.get("_lc_id")

    # ---------- 4. duplicates and conflicts ----------
    def dup_block(scope, key, kind_label):
        groups = df.groupby(key) if scope == "cross" else df.groupby(["filename", key])
        for k, g in groups:
            if len(g) < 2:
                continue
            if scope == "cross" and g.filename.nunique() < 2:
                continue
            decisions = sorted(g.counts_under_our_rules.fillna("<blank>").unique())
            exact = g.skill_name.nunique() == 1
            members = "; ".join(f"{r.filename.split('_library_')[1].replace('.xlsx','')} row {r.row} '{r.skill_name}' [{r.sector}] = {r.counts_under_our_rules}"
                                for r in g.itertuples())
            for r in g.to_dict("records"):
                if scope == "within":
                    issue = f"{'exact' if exact else kind_label} duplicate within workbook: {members}"
                    add(r, issue, MECH if exact or key == "n1" else SEMANTIC, check=f"dup_within_{key}",
                        priority="medium", reason="keep one row (or note why both are needed)")
                else:
                    issue = f"{'exact-name' if exact else kind_label} overlap across workbooks: {members}"
                    add(r, issue, MECH if exact or key == "n1" else SEMANTIC, check=f"overlap_cross_{key}", priority="low",
                        reason="overlap between IT and AI/Data is expected for shared items; listed for traceability only")
            if len(decisions) > 1:
                for r in g.to_dict("records"):
                    add(r, f"conflicting decisions for the same {'name' if key=='n1' else 'normalised name'} "
                           f"({scope} workbook): {decisions} :: {members}", MECH if key == "n1" else SEMANTIC,
                        check=f"conflict_{scope}_{key}", priority="high", reason="one item, one decision (or explain in note)")

    dup_block("within", "n1", "normalised")
    df2 = df.copy()
    # norm2 adds only groups not already caught by norm1
    n1_groups = set(df.groupby(["filename", "n1"]).filter(lambda g: len(g) > 1).set_index(["filename", "n1"]).index)
    dup_block("cross", "n1", "normalised")
    for scope in ("within", "cross"):
        groups = df.groupby(["filename", "n2"]) if scope == "within" else df.groupby("n2")
        for k, g in groups:
            if g.n1.nunique() < 2:  # identical at norm1 level: already reported
                continue
            if scope == "cross" and g.filename.nunique() < 2:
                continue
            decisions = sorted(g.counts_under_our_rules.fillna("<blank>").unique())
            members = "; ".join(f"{r.filename.split('_library_')[1].replace('.xlsx','')} row {r.row} '{r.skill_name}' = {r.counts_under_our_rules}" for r in g.itertuples())
            for r in g.to_dict("records"):
                add(r, f"possible duplicate after dropping parentheses/&/quotes ({scope}): {members}", SEMANTIC,
                    check=f"dup_{scope}_n2", priority="high" if len(decisions) > 1 else "low",
                    reason=("decisions differ: " + str(decisions)) if len(decisions) > 1 else "same decision; check if same Lightcast item")
    # same Lightcast ID used for different names / same name with different IDs
    ids = df.dropna(subset=["lc_id"])
    for k, g in ids.groupby("lc_id"):
        if g.n1.nunique() > 1:
            for r in g.to_dict("records"):
                add(r, f"Lightcast ID {k} appears with different names: {sorted(g.skill_name.unique())}", MECH,
                    check="same_id_diff_name", priority="high", reason="a pasted link probably belongs to another row")
        if len(g) > 1 and g.counts_under_our_rules.nunique() > 1:
            for r in g.to_dict("records"):
                add(r, f"Lightcast ID {k} has conflicting decisions {sorted(g.counts_under_our_rules.unique())}", MECH,
                    check="same_id_conflict", priority="high")

    # ---------- 5. semantic review candidates (heuristics; NOT confirmed problems) ----------
    cert_pat = re.compile(r"\b(certified|certification|credential|accredited|diploma|licen[cs]e[ds]?|licensure)\b|"
                          r"\b(CCNA|CCNP|CCIE|CCDA|CCDP|CISSP|CISM|CISA|CRISC|CGEIT|CEH|OSCP|OSCE|GIAC|GSEC|GCIH|MCSA|MCSE|MCSD|MCP|MCTS|"
                          r"MCITP|MCDBA|RHCE|RHCSA|RHCA|LPIC|VCP|VCAP|VCDX|PMP|CAPM|CASP|SSCP|CCSP|CDPSE|CIPP|CIPT|CompTIA|JNCIA|JNCIP|JNCIE|"
                          r"OCP|OCA|OCM)\b", re.I)
    cert_ok = re.compile(r"certificate (authority|authorities|management|services|pinning|revocation|signing|transparency|enrollment|lifecycle|store)|"
                         r"(ssl|tls|digital|x\.?509|public key|root|code signing|client|server|wildcard|self.signed) certificates?|"
                         r"license (management|server|compliance|key)|licensing|software asset|\bpki\b", re.I)
    trait_pat = re.compile(r"\b(attention to detail|detail[- ]oriented|self[- ]?(motivat|start|direct)|curiosity|curious|passion|"
                           r"integrity|dependab|adaptab|flexibility|initiative|resilien|persever|enthusias|positive attitude|work ethic|"
                           r"punctual|honest|empath|open[- ]minded|growth mindset|mindset|proactiv|ambiti|confiden|patien|willingness|"
                           r"eagerness|customer centric|customer focus|accountab)\w*", re.I)
    industry_pat = re.compile(r"\b(industry|industries|sector)\b|^(banking|healthcare|health care|retail|e-?commerce|fintech|insurance|"
                              r"automotive|manufacturing|pharmaceuticals?|oil and gas|government|telecommunications|telecom|hospitality|"
                              r"education|logistics|aerospace|defen[cs]e|utilities|energy|media|entertainment|real estate)$", re.I)
    routine_pat = re.compile(r"^(data entry|typing|keyboarding|filing|scanning|faxing|photocopying|printing|mail sorting|"
                             r"password resets?|answering (phones|calls)|phone support|ticket (logging|handling|routing)|"
                             r"unboxing|imaging computers|equipment setup|desk setup|data input|record keeping|cable pulling|"
                             r"inventory( management| tracking)?|scheduling|calendar management|note taking|copying|collating)$", re.I)
    law_pat = re.compile(r"\b(act|regulations?|regulatory|laws?|legislation|directive|statute|compliance|gdpr|hipaa|sox|sarbanes|"
                         r"pci[- ]?dss|pci|fisma|fedramp|nist|iso(/iec)?[ -]?\d{3,5}|cmmc|ccpa|cpra|glba|ferpa|coppa|dfars|itar|ear|stig|"
                         r"cis benchmarks?|cobit|coso|ssae|soc ?[123]|hitrust|eu ai act)\b", re.I)
    generic_names = {"data", "software", "computer", "computers", "hardware", "internet", "network", "networks", "testing",
                     "support", "documentation", "email", "e-mail", "technology", "information", "systems", "system",
                     "security", "management", "analysis", "reporting", "research", "design", "development", "operations",
                     "maintenance", "installation", "configuration", "monitoring", "integration", "storage", "server",
                     "servers", "database", "databases", "cloud", "files", "records", "applications", "tools", "devices",
                     "mathematics", "math", "statistics", "models", "modeling", "metrics", "dashboards", "reports"}
    for r in df.to_dict("records"):
        name, d, note = str(r["skill_name"]), r["counts_under_our_rules"], str(r["note"] or "")
        if d == "yes":
            if cert_pat.search(name) and not cert_ok.search(name):
                add(r, "marked yes but the name looks like a certification/credential", SEMANTIC, "no: certification",
                    "rule 5 / 'What does not count': certifications are never skills; confirm the name is a credential",
                    "high", "yes_certification_like")
            if trait_pat.search(name):
                add(r, "marked yes but the name looks like a trait / attitude", SEMANTIC, "no: trait",
                    "rule E: O*NET Work Styles / ESCO attitudes are traits", "high", "yes_trait_like")
            if industry_pat.search(name):
                add(r, "marked yes but the name looks like an industry or setting on its own", SEMANTIC, "no: industry",
                    "rule A / v8 rule 10: industries alone are not skills", "high", "yes_industry_like")
            if routine_pat.search(name):
                add(r, "marked yes but the name looks like a routine task", SEMANTIC, "depends on context",
                    "rule B / v8 rule 9: routine duties are tasks unless stated as a skill/method", "medium", "yes_routine_like")
            if law_pat.search(name):
                add(r, "marked yes but it is a law/regulation/standard/compliance item: counts only when the worker must apply it",
                    SEMANTIC, "depends on context",
                    "Read me: 'depends on context = e.g. a law or standard'; v8 rules 13-14; F (proposed) T2", "medium",
                    "yes_law_standard")
            if norm1(name) in generic_names:
                add(r, "marked yes but it is a generic single word; needs posting context", SEMANTIC, "depends on context",
                    "same treatment as the 148 'Generic term' rows already marked depends on context", "medium", "yes_generic")
        elif d == "no: certification":
            if not cert_pat.search(name) and "name does not say so" in note:
                add(r, "certification decision rests on an unverified claim (name does not say so)", SEMANTIC,
                    "", "confirm on the Lightcast page that the item's type is Certification", "low", "cert_unverified")
            elif not cert_pat.search(name) and not re.search(r"\b(professional|associate|expert|specialist|administrator|"
                                                             r"engineer|architect|analyst|practitioner|foundation|fundamentals|"
                                                             r"technician|developer|master|essentials|\+)\b|\+$", name, re.I):
                add(r, "marked certification but the name reads like a skill or tool", SEMANTIC, "", "check the Lightcast type",
                    "medium", "cert_name_skill_like")
        elif d == "depends on context":
            pass
    # IT rows: lightcast_type blank where Read me says to pick a type
    for f, g in df.groupby("filename"):
        blank = g[g.lightcast_type.isna()]
        for r in blank.to_dict("records"):
            add(r, "lightcast_type blank (drop-down column in Read me step 3)", MECH, check="missing_type", priority="low",
                reason="type was recorded only for certifications; Specialized/Common Skill not filled")

    fd = pd.DataFrame(findings)
    fd.to_csv(AUDIT / "workbook_findings_raw.csv", index=False)
    df.drop(columns=["n1", "n2"]).to_csv(AUDIT / "workbook_rows.csv", index=False)
    out["findings_by_check"] = {f"{k[0]} | {k[1]} | {k[2]}": int(v) for k, v in
                                fd.groupby(["filename", "check", "review_status"]).size().items()}
    (AUDIT / "workbook_audit.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "lists"}, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
