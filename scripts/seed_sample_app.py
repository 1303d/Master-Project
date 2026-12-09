"""Seed the app-state store with FICTIONAL sample data for the demo (write-side plan sections 3, 6, 7, 8).
Free, local, deterministic (fixed seed, fixed timestamps, fixed IDs). Refuses to seed a store that already has an org.

  python scripts/migrate_app.py && python scripts/seed_sample_app.py   # env APP_STATE_DB overrides the file

Everything written here has provenance 'sample': 1 org, 5 personas (HM, HR, TA, admin, employee), 30 people (names end in
"(sample)"), 300 recognition events on real skills / IWA groups of each person's role, HR opt-in consent for every
third person, 3 sample requisitions in the demo roles (systems / network admin: Posted with its status history;
paralegal / legal assistant: Draft; data scientist: With HR), and engagement for the Posted one.
Company standard list (v1.1.0): from config/company_standards.yaml into org_standard_skills; every sample requisition
gets those items too. Item reasons come from the API templates (app/reasons.py).
The demo avoids contracts, compliance and security (thin or unstable role pages; checklist E18): no sample person or
requisition uses them.
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from app import reasons, state  # noqa: E402

STANDARDS = ROOT / "config/company_standards.yaml"

SEED = 20261211
T0 = "2026-12-05T00:00:00Z"
AVOID_ROLES = {"contracts", "compliance", "security"}       # checklist E18
ORG = "org-sample"
USERS = [("u-hm", "Hiring Manager (sample)", "hiring_manager"), ("u-hr", "HR Partner (sample)", "hr"),
         ("u-ta", "Talent Acquisition (sample)", "ta"), ("u-admin", "Demo Admin (sample)", "admin"),
         ("u-emp", "Employee (sample)", "employee")]    # 1.3.0: read-only, posted roles only (migration 0007)
FIRST = ["Alex", "Blake", "Casey", "Dana", "Eli", "Frankie", "Gray", "Harper", "Indy", "Jules", "Kai", "Lane", "Morgan",
         "Noel", "Oakley", "Parker", "Quinn", "Reese", "Sage", "Tatum"]
LAST = ["Ashford", "Brookline", "Calder", "Dunmore", "Everly", "Fairwood", "Glenhart", "Holloway", "Ingram", "Jessop"]


def standards(r) -> list[str]:
    """Skill IDs of config/company_standards.yaml; each name must match the read side."""
    import yaml
    cfg = yaml.safe_load(STANDARDS.read_text(encoding="utf-8"))
    if cfg["org_id"] != ORG:
        raise SystemExit(f"STOP: {STANDARDS} is for org {cfg['org_id']!r}, the sample org is {ORG!r}")
    sk = r.skills()
    out = []
    for x in cfg["skills"]:
        if x["skill_id"] not in sk.index or sk.skill_name[x["skill_id"]] != x["name"]:
            raise SystemExit(f"STOP: {STANDARDS}: {x} does not match a read-side skill (GET /skills?q=...)")
        out.append(x["skill_id"])
    if len(set(out)) != len(out):
        raise SystemExit(f"STOP: {STANDARDS}: duplicate skill")
    return out


def seed(path=None, repo=None) -> dict:
    from app.main import SuggestIn, boolish, repo as _repo, requirements_suggest
    r = repo or _repo()
    state.migrate(path)
    c = state.connect(path)
    try:
        if c.execute("select count(*) from orgs").fetchone()[0]:
            return {"seeded": False, "reason": "store already has an org"}
        rng = random.Random(SEED)
        version = r.settings()["taxonomy_version"]
        c.execute("insert into orgs values (?,?,?,?)", (ORG, "Sample Org (fictional)", "sample", T0))
        for uid, name, role in USERS:
            c.execute("insert into users values (?,?,?,?,?,?)", (uid, ORG, name, None, "sample", T0))
            c.execute("insert into user_roles values (?,?)", (uid, role))
        std = standards(r)
        c.executemany("insert into org_standard_skills values (?,?,?,?,?)",
                      [(ORG, s, i, "u-admin", T0) for i, s in enumerate(std)])
        roles = sorted(x for x in r.roles().role_id if x not in AVOID_ROLES)
        rgs = dict(zip(r.roles().role_id, r.roles().role_group))
        names = [f"{f} {l} (sample)" for f in FIRST for l in LAST]
        rng.shuffle(names)
        n_ev = 0
        for i in range(30):
            pref, rid = f"P-{i + 1:04d}", roles[i % len(roles)]
            c.execute("insert into people values (?,?,?,?,?)", (pref, ORG, names[i], rid, "sample"))
            sk = r.role_skill_stats(rgs[rid], "all").sort_values(["share", "skill_id"], ascending=[False, True])
            sk = list(sk.skill_id.head(15))
            iw = r.role_group_stats(rgs[rid], "all").sort_values(["share", "iwa_id"], ascending=[False, True])
            iw = list(iw.iwa_id.head(10))
            for j in range(10):
                skill, iwa = (rng.choice(sk), None) if rng.random() < 0.5 or not iw else (None, rng.choice(iw))
                day = f"2026-{rng.randint(1, 11):02d}-{rng.randint(1, 28):02d}"
                c.execute("insert into recognition_events values (?,?,?,?,?,?)",
                          (f"E-{i + 1:04d}-{j:02d}", pref, skill, iwa, day, "sample"))
                n_ev += 1
            if i % 3 == 0:
                c.execute("insert into consent values (?,?,?,?,?,?,?)", (f"C-{pref}-hr", pref,
                          "recognition_visible_to_hr", None, T0, None, "sample_seed"))
        # sample requisitions
        reqs = [("S-REQ-1", "Systems Administrator (sample)", "systems-network-admin", "Posted"),
                ("S-REQ-2", "Litigation Paralegal (sample)", "paralegal-legal-assistant", "Draft"),
                ("S-REQ-3", "Data Scientist (sample)", "data-scientist", "With HR")]
        flow = [("Draft", "With HR", "u-hm"), ("With HR", "Approved", "u-hr"), ("Approved", "Sent to TA", "u-hr"),
                ("Sent to TA", "Posted", "u-ta")]
        for rid_, title, role_id, status in reqs:
            steps = flow[:{"Posted": 4, "With HR": 1, "Draft": 0}[status]]
            c.execute("insert into requisitions (req_id, org_id, owner_user_id, title, role_id, seniority, taxonomy_version, "
              "status, row_version, provenance, created_at, updated_at) values (?,?,?,?,?,?,?,?,?,?,?,?)",
                      (rid_, ORG, "u-hm", title, role_id, "all", version, status, 1 + len(steps), "sample", T0, T0))
            iw = r.role_group_stats(rgs[role_id], "all").sort_values(["share", "iwa_id"], ascending=[False, True])
            tasks = list(iw.iwa_id.head(2 if status == "Draft" else 3))
            sec = requirements_suggest(SuggestIn(role_id=role_id, seniority="all", iwa_ids=tasks,
                                                 company_standard=std), r)["data"]
            common_groups = set(iw.iwa_id[iw.also_common.map(lambda v: boolish(v) is True)])
            items = [("task", t, "posting_data", None, reasons.task_group(rgs[role_id], t in common_groups))
                     for t in tasks]
            items += [("skill", s["skill_id"], "posting_data", "needed_for_tasks", s["reason"])
                      for s in sec["needed_for_tasks"][:5]]
            items += [("skill", s["skill_id"], "posting_data", "common_for_role", s["reason"])
                      for s in sec["common_for_role"][:3]]
            items += [("skill", s, "company_standard", "company_standard", reasons.company_standard()) for s in std]
            for pos, (k, ref, src, section, reason) in enumerate(items):
                c.execute("insert into requisition_items (item_id, req_id, kind, ref_id, source, section, reason, "
                          "user_note, position) values (?,?,?,?,?,?,?,?,?)",
                          (f"{rid_}-I{pos:02d}", rid_, k, ref, src, section, reason, None, pos))
            for n, (a, b, who) in enumerate(steps):
                c.execute("insert into requisition_status_log values (?,?,?,?,?,?,?,?)",
                          (f"{rid_}-L{n}", rid_, n + 1, a, b, who, None, f"2026-12-0{n + 1}T09:00:00Z"))
        # sample engagement (aggregate job-posting metrics) for the Posted requisition only
        views = 0
        for w in range(4):
            period = f"2026-11-{2 + 7 * w:02d}"
            views = rng.randint(40, 120)
            started = rng.randint(5, max(6, views // 4))
            submitted = rng.randint(1, started)
            for m, v in (("posting_views", views), ("applications_started", started),
                         ("applications_submitted", submitted)):
                c.execute("insert into engagement_metrics values (?,?,?,?,?)", ("S-REQ-1", m, period, v, "sample"))
        c.commit()
        return {"seeded": True, "people": 30, "recognition_events": n_ev, "requisitions": len(reqs),
                "company_standard": len(std)}
    finally:
        c.close()


if __name__ == "__main__":
    print(state.db_path(), seed())
