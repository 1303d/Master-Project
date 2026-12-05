"""Task row status policy (config/task_row_policy_v1_1.yaml = current; v1 kept for the record). Pure and deterministic: no randomness, no I/O but the
policy file. Adds per row:
  policy_category   accepted | informational | auto_fixed | blocked   (first match: blocked > auto_fixed > ...)
  usable            True for accepted, informational, auto_fixed
  responsibility_model   the model's label (always kept)
  responsibility         the R13 wording result (r13_computed) for auto_fixed rows; else the model's label
  responsibility_changed True when auto-fix changed the label
  blocking_flags / auto_fix_flags / informational_flags   the matched flag names
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "config/task_row_policy_v1_1.yaml"
POLICY_V1 = ROOT / "config/task_row_policy_v1.yaml"


class UnknownFlag(ValueError):
    pass


def load(path: Path = POLICY) -> dict:
    p = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return {"version": p["version"], "informational": set(p["informational"]),
            "auto_fix": set(p["auto_fix"]["flags"] or []), "blocking": set(p["blocking"]["flags"]),
            "rule_label_column": p["auto_fix"].get("keep_rule_label_in"),
            "rejected_prefix": p["blocking"]["statuses_prefix"]}


def flag_names(flags: str) -> list[str]:
    return [f.split(":")[0].strip() for f in str(flags or "").split(";") if f.strip()]


def unknown_flags(rows: pd.DataFrame, pol: dict) -> dict:
    known = pol["informational"] | pol["auto_fix"] | pol["blocking"]
    s = pd.Series([f for x in rows["flags"] for f in flag_names(x) if f not in known], dtype=str)
    return s.value_counts().to_dict()


def apply(rows: pd.DataFrame, pol: dict) -> pd.DataFrame:
    unk = unknown_flags(rows, pol)
    if unk:
        raise UnknownFlag(f"flags not in policy {pol['version']}: {unk}")
    out = rows.copy()
    names = out["flags"].map(flag_names)
    pick = lambda group: names.map(lambda fs: ";".join(f for f in dict.fromkeys(fs) if f in pol[group]))
    out["blocking_flags"], out["auto_fix_flags"], out["informational_flags"] = (
        pick("blocking"), pick("auto_fix"), pick("informational"))
    rejected = out["status"].astype(str).str.startswith(pol["rejected_prefix"])
    blocked = rejected | (out["blocking_flags"] != "")
    fix = ~blocked & (out["auto_fix_flags"] != "")
    info = ~blocked & ~fix & (out["informational_flags"] != "")
    out["policy_category"] = "accepted"
    out.loc[info, "policy_category"] = "informational"
    out.loc[fix, "policy_category"] = "auto_fixed"
    out.loc[blocked, "policy_category"] = "blocked"
    out["usable"] = ~blocked
    out["responsibility_model"] = out["responsibility"]
    out.loc[fix, "responsibility"] = out.loc[fix, "r13_computed"]
    out["responsibility_changed"] = out["responsibility"] != out["responsibility_model"]
    if pol.get("rule_label_column"):
        out[pol["rule_label_column"]] = out["r13_computed"]
    out["policy_version"] = pol["version"]
    return out
