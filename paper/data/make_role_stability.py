"""Write paper/data/role_stability_displayed.csv for Fig. 4 from the report data (no typed values).

Source: reports/integration/map_followups.json -> "demo_roles" (made by scripts/map_followups.py, part3):
displayed_only_median_jaccard = median top-5 Jaccard over the displayed task groups of each role
(combined role page, 20 subsamples of 80%; plan reports/integration/map_eval_plan.md).
Run from the repo root: py paper/data/make_role_stability.py
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "reports" / "integration" / "map_followups.json"
OUT = Path(__file__).with_name("role_stability_displayed.csv")
SHORT = {  # display labels only
    "systems / network admin": "sysadmin/network", "paralegal / legal assistant": "paralegal",
    "data scientist": "data scientist", "IT management / DBA": "IT mgmt/DBA", "support / help desk": "help desk",
    "ML / AI engineer": "ML/AI engineer", "data engineer": "data engineer", "data analyst": "data analyst",
    "attorney / counsel": "attorney/counsel", "cloud / devops / SRE": "cloud/DevOps/SRE", "contracts": "contracts",
    "security": "security", "compliance": "compliance",
}

rows = json.loads(SRC.read_text(encoding="utf-8"))["demo_roles"]
rows = sorted(rows, key=lambda r: r["displayed_only_median_jaccard"])  # lowest at the bottom of the chart
with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["i", "label", "stability", "postings"])
    for i, r in enumerate(rows, 1):
        w.writerow([i, SHORT[r["role_group"]], r["displayed_only_median_jaccard"], r["postings"]])
print(f"{len(rows)} roles -> {OUT}")
