"""Serving API, read side (FastAPI). No LLM calls; no clustering per request. Only /roles/match and /tasks/match embed
the request text with one small local model (bge-small, pinned revision).

  python -m uvicorn app.main:app --port 8000          (from the repo root, after python scripts/build_serving_db.py)

Every response: {"taxonomy_version", "provenance", "data"}; "Pending" where a value is not measured. No posting IDs,
no company names, no raw posting text (evidence quotes are masked at build time).
"""
from __future__ import annotations

import math
import sys
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
from app import hints, reasons, rules  # noqa: E402
from app.repository import SQLiteRepository  # noqa: E402

PENDING = "Pending"
WARMUP_TITLE = "data engineer"   # fixed internal title for the startup warm-up (no user data)
API_VERSION = "1.3.2"   # API contract version: docs/api/openapi_v1.json (tests/test_api_contract.py); bump on any change
@asynccontextmanager
async def lifespan(_app):
    """Load the read side once at startup (serving data is read-only per release); print where from and how long."""
    import time
    from app import state
    t = time.perf_counter()
    src = getattr(repo(), "source", None) or (f"{state.backend()} (full load, SERVING_FULL_LOAD=1)"
                                              if state.is_pg() else "sqlite")
    print(f"serving data loaded from {src} in {time.perf_counter() - t:.1f} s", flush=True)
    t = time.perf_counter()                 # warm-up: load the language model now, not on the first user's search
    roles_match(TitleIn(title=WARMUP_TITLE), repo())
    print(f"warm-up title match done in {time.perf_counter() - t:.1f} s", flush=True)
    yield
    if state.is_pg():
        from app import pg
        pg.close_pools()


app = FastAPI(title="Taxonomy serving API", version=API_VERSION, lifespan=lifespan,
              description="Read side (taxonomy facts and statistics) and write side (demo app state, sample data). "
                          "Guide: docs/frontend_api_guide.md")


@app.middleware("http")
async def data_backend_header(request, call_next):
    """Header X-Data-Backend: sqlite | postgres | supabase on every answer, so test and load scripts can refuse to run against
    Supabase without --allow-supabase-egress (scripts/egress_guard.py). A header: not part of the OpenAPI contract."""
    import time
    from app import state
    t = time.perf_counter()
    resp = await call_next(request)
    resp.headers["X-Data-Backend"] = state.backend()
    resp.headers["Server-Timing"] = f"app;dur={(time.perf_counter() - t) * 1000:.1f}"   # server time only (load tests)
    return resp


# ------------------------------------------------- hosted demo: access code (env ACCESS_CODE; unset = open, as locally)
OPEN_PATHS = {"/health", "/admin/reset"}   # /admin/reset has its own token (RESET_TOKEN); unset token = 404


DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")   # stay closed while ACCESS_CODE is set, even if not required


def access_code() -> str:
    import os
    return os.getenv("ACCESS_CODE", "").strip()


def access_code_required() -> bool:
    """Env ACCESS_CODE_REQUIRED (default true). false = the API is open (no 401, so the UI never asks), but the
    docs paths still need the code. The code itself (ACCESS_CODE) stays set."""
    import os
    return os.getenv("ACCESS_CODE_REQUIRED", "true").strip().lower() not in ("false", "0", "no", "off")


@app.middleware("http")
async def access_code_gate(request, call_next):
    """With ACCESS_CODE set (the hosted demo), every request except OPEN_PATHS and CORS preflights needs the header
    X-Access-Code with that code; else 401 and no data. With ACCESS_CODE_REQUIRED=false only DOCS_PATHS need it."""
    import hmac
    from fastapi.responses import JSONResponse
    from app import state
    code = access_code()
    path = request.url.path
    guarded = access_code_required() or path.startswith(DOCS_PATHS)
    if code and guarded and request.method != "OPTIONS" and path not in OPEN_PATHS:
        given = request.headers.get("X-Access-Code", "")
        if not hmac.compare_digest(given.encode(), code.encode()):
            resp = JSONResponse({"detail": "access code required"}, status_code=401)
            resp.headers["X-Data-Backend"] = state.backend()
            return resp
    return await call_next(request)


# ------------------------------------------------- hosted demo: rate limit per browser session (env; unset/0 = off)
# A demo room shares one IP, so the main limits are per browser: RATE_LIMIT_PER_MIN (requests) and
# RATE_LIMIT_WRITE_PER_MIN (calls that change data; the three POST searches in SEARCH_POSTS count as reads) per
# browser, keyed on the cookie RATE_COOKIE (random, set by this middleware). Not the sign-in cookie: that one is the
# same for everyone signed in as the same persona. Ceilings: RATE_LIMIT_IP_PER_MIN per visitor IP (also catches a
# client that drops cookies) and RATE_LIMIT_HOP_PER_MIN per connecting address (catches a forged X-Forwarded-For).
# One replica, so the counts live in memory. Not counted: /health, /admin/reset (own token), CORS preflights.
# Hosted values: runbook section 6.
RATE_HITS: dict = {}
RATE_COOKIE = "rate_id"
SEARCH_POSTS = {"/roles/match", "/tasks/match", "/requirements/suggest"}


def rate_limits() -> tuple[int, int, int, int]:
    """(per browser, writes per browser, per IP, per connecting hop), each per minute; 0 = no limit."""
    import os
    def n(k):
        try:
            return max(0, int(os.getenv(k, "0")))
        except ValueError:
            return 0
    return (n("RATE_LIMIT_PER_MIN"), n("RATE_LIMIT_WRITE_PER_MIN"), n("RATE_LIMIT_IP_PER_MIN"),
            n("RATE_LIMIT_HOP_PER_MIN"))


def client_keys(request) -> tuple[str, str]:
    """(client, hop). Azure's ingress appends the address it sees to X-Forwarded-For; Netlify's proxy appends the
    visitor's before that. So the last entry is the connecting hop, and the one before it (if any) the visitor."""
    xff = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    host = request.client.host if request.client else "unknown"
    hop = xff[-1] if xff else host
    return (xff[-2] if len(xff) >= 2 else hop), hop


def rate_check(key: str, limit: int, now: float) -> int:
    """Count one request for key in the last 60 s; return 0 if allowed, else the seconds to wait."""
    from collections import deque
    q = RATE_HITS.setdefault(key, deque())
    while q and q[0] <= now - 60:
        q.popleft()
    if len(q) >= limit:
        return max(1, int(q[0] + 60 - now) + 1)
    q.append(now)
    return 0


@app.middleware("http")
async def rate_limit(request, call_next):
    import re
    import secrets
    import time
    from fastapi.responses import JSONResponse
    from app import state
    per_min, write_per_min, ip_per_min, hop_per_min = rate_limits()
    path = request.url.path
    if not (per_min or write_per_min or ip_per_min or hop_per_min) or request.method == "OPTIONS" \
            or path in OPEN_PATHS:
        return await call_next(request)
    now = time.monotonic()
    if len(RATE_HITS) > 10000:                           # forget idle keys
        for k in [k for k, q in RATE_HITS.items() if not q or q[-1] <= now - 60]:
            del RATE_HITS[k]
    rid = request.cookies.get(RATE_COOKIE, "")
    new_rid = not re.fullmatch(r"[0-9a-f]{32}", rid)
    if new_rid:
        rid = secrets.token_hex(16)
    client, hop = client_keys(request)
    checks = [("hop:" + hop, hop_per_min), ("ip:" + client, ip_per_min), ("browser:" + rid, per_min)]
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and path not in SEARCH_POSTS:
        checks.append(("write:" + rid, write_per_min))
    for key, limit in checks:
        wait = rate_check(key, limit, now) if limit else 0
        if wait:
            resp = JSONResponse({"detail": "too many requests, try again shortly"}, status_code=429)
            resp.headers["Retry-After"] = str(wait)
            resp.headers["X-Data-Backend"] = state.backend()
            break
    else:
        resp = await call_next(request)
    if new_rid:
        resp.set_cookie(RATE_COOKIE, rid, httponly=True, samesite="lax")
    return resp


def cors_origins() -> list[str]:
    """Allowed browser origins, from env CORS_ORIGINS (comma-separated), e.g.
    "http://localhost:5173,http://localhost:3000" (set by scripts/run_demo.ps1). Unset = no cross-origin access."""
    import os
    return [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]


def cors_origin_regex() -> str | None:
    r"""Optional env CORS_ORIGIN_REGEX, e.g. the Netlify site and its deploy previews:
    ^https://([a-z0-9-]+--)?SITE\.netlify\.app$"""
    import os
    return os.getenv("CORS_ORIGIN_REGEX", "").strip() or None


if cors_origins() or cors_origin_regex():
    from fastapi.middleware.cors import CORSMiddleware
    app.add_middleware(CORSMiddleware, allow_origins=cors_origins(), allow_origin_regex=cors_origin_regex(),
                       allow_credentials=True, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Content-Type", "X-Access-Code"])


@lru_cache(maxsize=1)
def repo() -> SQLiteRepository:
    """The read side, loaded once. sqlite: the local file. supabase: the same local release file, checked against the
    one-row serving.release in Supabase (no full download; app/repository.py cached_supabase_repository)."""
    from app import state
    if state.is_pg():
        from app.repository import cached_supabase_repository
        return cached_supabase_repository()
    return SQLiteRepository()


@lru_cache(maxsize=1)
def _encoder():
    from task_taxonomy.embed import encoder
    return encoder(repo().config["match_model"])


def embed(text: str) -> np.ndarray:
    return _encoder()([text])[0]


def val(x):
    """JSON-safe value; missing / NaN -> 'Pending'."""
    if x is None or (isinstance(x, float) and math.isnan(x)) or x is pd.NA:
        return PENDING
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return round(float(x), 4)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def boolish(x):
    """SQLite stores booleans as 0/1 (or NULL when not measured)."""
    if isinstance(x, str):
        return {"True": True, "False": False, "1": True, "0": False}.get(x, PENDING)
    if x is None or x is pd.NA or (isinstance(x, (float, np.floating)) and math.isnan(x)):
        return PENDING
    return bool(x)


def env(r: SQLiteRepository, data):
    s = r.settings()
    return {"taxonomy_version": s["taxonomy_version"], "provenance": s["provenance"], "data": data}


def role_or_404(r, role_id):
    x = r.roles()
    x = x[x.role_id == role_id]
    if x.empty:
        raise HTTPException(404, f"unknown role_id {role_id}")
    return x.iloc[0]


def skill_item(r, skill_id, **extra):
    s = r.skills().loc[skill_id]
    topic = None if s.topic_id == "-1" else s.topic_id                 # label -1 is never a group
    return {"skill_id": skill_id, "name": s.skill_name, "esco_id": s.esco_id or None, "topic_id": topic,
            "topic_membership": s.label, **hints.hint(skill_id), **{k: val(v) for k, v in extra.items()}}


# ---------------------------------------------------------------- endpoints
@app.get("/health")
def health():
    """Liveness only: no database call, no access code (uptime checks)."""
    return {"ok": True}


@app.post("/admin/reset", include_in_schema=False)
def admin_reset(request: Request):
    """Nightly demo reset (hosted demo): header X-Reset-Token must equal env RESET_TOKEN. Unset token = 404.
    Empties the app-state store and re-seeds the fictional sample data (scripts/reset_demo.py)."""
    import hmac
    import os
    tok = os.getenv("RESET_TOKEN", "").strip()
    if not tok:
        raise HTTPException(404, "Not Found")
    if not hmac.compare_digest(request.headers.get("X-Reset-Token", "").encode(), tok.encode()):
        raise HTTPException(403, "wrong reset token")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import reset_demo
    out = reset_demo.reset(confirm_shared=True, repo=repo())
    return {"ok": True, "seeded": out.get("seeded"), "requisitions": out.get("requisitions")}


@app.get("/roles")
def get_roles(r: SQLiteRepository = Depends(repo)):
    out = []
    for x in r.roles().itertuples():
        c = r.cells(x.role_group).sort_values("seniority")
        out.append({"role_id": x.role_id, "role_group": x.role_group, "sector": x.sector, "n_postings": int(x.n_postings),
                    "seniority": [{"seniority": s.seniority, "n_postings": int(s.n_postings), "level": s.level}
                                  for s in c.itertuples()]})
    return env(r, out)


@app.get("/roles/{role_id}/tasks")
def get_role_tasks(role_id: str, seniority: str = "all", limit: int = Query(25, ge=1, le=300),
                   r: SQLiteRepository = Depends(repo)):
    role = role_or_404(r, role_id)
    st = r.role_group_stats(role.role_group, seniority)
    if st.empty:
        raise HTTPException(404, f"no statistics for seniority {seniority!r}")
    st = st.sort_values(["share", "iwa_id"], ascending=[False, True]).head(limit)
    reps = r.representatives(role.role_group)
    iw = r.iwas()
    k = r.config["representatives"]
    out = []
    for x in st.itertuples():
        common = boolish(x.also_common)
        rp = reps[reps.iwa_id == x.iwa_id].sort_values("rank").head(k) if len(reps) else reps
        out.append({"iwa_id": x.iwa_id, "iwa": iw.iwa[x.iwa_id], "gwa": iw.gwa[x.iwa_id],
                    "share": val(x.share), "n_found": int(x.n_found), "n_postings": int(x.n_postings),
                    "common": common, "borderline": boolish(x.borderline),
                    "level": "cell" if x.level == "cell" else "role",
                    "reason": reasons.task_group(role.role_group, common is True),
                    "representative_tasks": [{"wording": p.wording, "mentions": int(p.mentions),
                                              "postings": int(p.postings)} for p in rp.itertuples()]})
    return env(r, {"role_id": role_id, "seniority": seniority, "common_share": r.config["common_share"], "groups": out})


def not_blank(v: str) -> str:
    """Hard-case suite M05: text of only spaces is empty input (422), not a match for ""."""
    if not v.strip():
        raise ValueError("must not be empty or only spaces")
    return v


class TitleIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    _not_blank = field_validator("title")(not_blank)


# v1.2.0 "not covered" cut-off on the best raw title cosine: the 5th percentile of the in-scope leave-one-out scores,
# rule fixed before computing (scripts/title_scope_threshold.py -> reports/integration/title_scope_threshold.json).
# Chosen on existing data, never on tests/e2e/hard_cases.yaml. Do not re-tune.
TITLE_SCOPE_TAU = 0.7953


@app.post("/roles/match")
def roles_match(body: TitleIn, r: SQLiteRepository = Depends(repo)):
    """Top 3 role families for a job title (data: scores are shares that sum to 1, best first).
    v1.2.0: covered = false when the title's best raw similarity to any known title is below a fixed cut-off; then
    reason is a fixed sentence (no numbers) and the UI shows the full role list. The 3 candidates are still returned.
    covered = true: reason is null."""
    keys, V = r.vectors("title")
    sim = V @ embed(body.title.strip().lower())
    covered = bool(sim.max() >= TITLE_SCOPE_TAU)
    k = r.config["match_title_neighbours"]
    top = np.lexsort((np.arange(len(sim)), -sim))[:k]
    t = r.titles()
    score = {}
    for i in top:
        d = t[t.title_norm == keys[i]]
        for rg, n in zip(d.role_group, d.n):
            score[rg] = score.get(rg, 0.0) + float(sim[i]) * n / d.n.sum()
    tot = sum(score.values()) or 1.0
    ro = r.roles().set_index("role_group")
    best = sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    return {**env(r, [{"role_id": ro.role_id[g], "role_group": g, "score": round(s / tot, 4),
                       "n_postings": int(ro.n_postings[g])} for g, s in best]),
            "covered": covered, "reason": None if covered else reasons.title_not_covered()}


class TaskIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    _not_blank = field_validator("text")(not_blank)
    role_id: str | None = None
    limit: int = Field(5, ge=1, le=20)


def match_tasks(r, v: np.ndarray, role_group: str | None, limit: int, exclude: frozenset = frozenset()) -> list[dict]:
    """Nearest unique tasks (cosine) -> their IWA group (role-specific mapping when a role is given).
    Rule from config (task_match_rule, frozen on dev; scripts/duty_iwa_eval.py):
      R1_k*: group score = sum of the similarities of the task_match_k nearest tasks in the group (cosine-weighted vote);
      R0:    group score = its best task similarity over match_task_neighbours tasks (rule before 2026-12-05).
    exclude: unique-task IDs left out of the index (used only by the held-out check)."""
    keys, V = r.vectors("task")
    sim = V @ v
    if exclude:
        sim = np.where([k in exclude for k in keys], -np.inf, sim)
    vote = str(r.config.get("task_match_rule", "R0")).startswith("R1")
    k = r.config["task_match_k"] if vote else r.config["match_task_neighbours"]
    top = np.lexsort((np.arange(len(sim)), -sim))[:k]
    tasks = r.tasks().set_index("group_id")
    tri = r.task_role_iwa(role_group) if role_group else {}
    groups = {}
    for i in top:
        g = keys[i]
        groups.setdefault(tri.get(g, tasks.iwa_id[g]), []).append((float(sim[i]), tasks.wording[g]))
    iw = r.iwas()
    gs = {g: (sum(s for s, _ in v_) if vote else v_[0][0]) for g, v_ in groups.items()}
    best = sorted(groups.items(), key=lambda kv: (-gs[kv[0]], kv[0]))[:limit]
    return [{"iwa_id": g, "iwa": iw.iwa[g], "gwa": iw.gwa[g], "score": round(gs[g], 4),
             "nearest_tasks": [{"wording": w, "similarity": round(s, 4)} for s, w in v_[:3]]} for g, v_ in best]


@app.post("/tasks/match")
def tasks_match(body: TaskIn, r: SQLiteRepository = Depends(repo)):
    role = role_or_404(r, body.role_id) if body.role_id else None
    return env(r, match_tasks(r, embed(body.text.strip()), role.role_group if role is not None else None, body.limit))


class SuggestIn(BaseModel):
    role_id: str
    seniority: str = "all"
    iwa_ids: list[str] = Field(default_factory=list, max_length=50)
    company_standard: list[str] | None = None
    added_by_user: list[str] = Field(default_factory=list, max_length=200)


def org_standard_ids(request: Request | None) -> list[str]:
    """The company standard list of the caller's org (signed in), else of the sample org (the demo has one org).
    No app-state store -> empty list."""
    from app import state, write
    p = state.db_path()
    if not state.exists(p):
        return []
    c = state.connect(p)
    try:
        uid = write.verify(request.cookies.get(write.COOKIE)) if request is not None else None
        row = c.execute("select org_id from users where user_id = ?", (uid,)).fetchone() if uid else None
        org = row["org_id"] if row else write.DEFAULT_ORG
        try:
            return [x[0] for x in c.execute("select skill_id from org_standard_skills where org_id = ? "
                                            "order by position", (org,))]
        except Exception:                                   # store not migrated to 0005 yet
            return []
    finally:
        c.close()


@app.post("/requirements/suggest")
def requirements_suggest(body: SuggestIn, r: SQLiteRepository = Depends(repo), request: Request = None):
    """Sections. Precedence (v1.1.0): a skill on the company standard list is shown only under company_standard;
    it is left out of needed_for_tasks and common_for_role. company_standard in the body overrides the org's list.
    v1.1.2: needed_for_tasks_empty lists each chosen task group with no skill in needed_for_tasks, with a reason."""
    role = role_or_404(r, body.role_id)
    cfg = r.config
    rs = r.role_skill_stats(role.role_group, body.seniority)
    if rs.empty:
        raise HTTPException(404, f"no statistics for seniority {body.seniority!r}")
    counts = r.role_skill_stats(role.role_group, "all")
    counts = dict(zip(counts.skill_id, counts.n_found))
    need = rules.needed_for_tasks(r.role_links(role.role_group, body.seniority)[["iwa_id", "skill_id", "support", "lift"]],
                                  r.cross_links()[["iwa_id", "skill_id", "support", "lift"]], counts,
                                  sorted(set(body.iwa_ids)), cfg["cross_role_min_role_postings"])
    need["lift"] = need.lift.astype(float)
    known = set(r.skills().index)
    std = body.company_standard if body.company_standard is not None else org_standard_ids(request)
    std = [s for s in dict.fromkeys(std) if s in known]
    need = need[~need.skill_id.isin(std)]
    common = rules.common_for_role(rs, cfg["common_share"], cfg["min_postings_cell"], set(need.skill_id) | set(std))
    taken = set(need.skill_id) | set(common.skill_id) | set(std)
    iw = r.iwas().iwa
    chosen = [g for g in sorted(set(body.iwa_ids))]
    linked = {s: [iw[g] for g in chosen if g in set(d.iwa_id)] for s, d in need.groupby("skill_id")}
    added = [skill_item(r, s, reason=reasons.added_by_user()) for s in dict.fromkeys(body.added_by_user)
             if s in known and s not in taken]
    data = {"role_id": body.role_id, "seniority": body.seniority, "level": str(rs.level.iloc[0]),
            "needed_for_tasks": [skill_item(r, x.skill_id, iwa_id=x.iwa_id, support=x.support, lift=x.lift,
                                            link_scope=x.link_scope, reason=reasons.needed(linked[x.skill_id]))
                                 for x in need.itertuples()],
            "common_for_role": [skill_item(r, x.skill_id, share=x.share, n_found=x.n_found, n_postings=x.n_postings,
                                           borderline=boolish(x.borderline), reason=reasons.common(role.role_group))
                                for x in common.itertuples()],
            "company_standard": [skill_item(r, s, reason=reasons.company_standard()) for s in std],
            "added_by_user": added,
            "needed_for_tasks_empty": [{"iwa_id": g, "iwa": iw[g], "reason": reasons.needed_empty()}
                                       for g in chosen if g in iw.index and g not in set(need.iwa_id)],
            "thresholds": {k: cfg[k] for k in ("common_share", "min_postings_cell", "link_min_support",
                                               "cross_role_min_role_postings")}}
    return env(r, data)


@app.get("/skills/{skill_id}/why")
def skill_why(skill_id: str, role: str | None = None, r: SQLiteRepository = Depends(repo)):
    if skill_id not in r.skills().index:
        raise HTTPException(404, f"unknown skill_id {skill_id}")
    rg = role_or_404(r, role).role_group if role else None
    if rg:
        rs = r.role_skill_stats(rg, "all")
        x = rs[rs.skill_id == skill_id]
        found, of = (int(x.n_found.iloc[0]), int(x.n_postings.iloc[0])) if len(x) else (0, int(role_or_404(r, role).n_postings))
        links = r.role_links(rg, "all")
        groups = sorted(set(links.iwa_id[links.skill_id == skill_id]))
    else:
        found = sum(int(d[d.skill_id == skill_id].n_found.sum()) for (g, s), d in r._rss.items() if s == "all")
        of, groups = int(r.settings()["open_postings"]), []
    q = r.evidence(skill_id, rg or "all")
    return env(r, {**skill_item(r, skill_id), "description": hints.full_description(skill_id), "role_id": role, "found_in": found, "of_postings": of,
                   "summary": f"found in {found} of {of} postings", "quote": q or PENDING,
                   "linked_iwa_groups": groups})


@app.get("/skills")
def skills_search(q: str = Query(..., min_length=2, max_length=100), limit: int = Query(20, ge=1, le=100),
                  r: SQLiteRepository = Depends(repo)):
    s = r.skills().reset_index(drop=True)
    hit = s[s.skill_name.str.lower().str.contains(q.lower(), regex=False)]
    hit = hit.assign(_l=hit.skill_name.str.len()).sort_values(["_l", "skill_name", "skill_id"]).head(limit)
    return env(r, [skill_item(r, x) for x in hit.skill_id])


# ---------------------------------------------------------------- write side (app state; docs/write_side_plan.md)
from app.write import router as _write_router  # noqa: E402

app.include_router(_write_router)
