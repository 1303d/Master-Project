"""Serving API, write side (docs/write_side_plan.md, MUST items for the 2026-12-11 demo). No LLM calls, no paid calls.

App state lives in its own SQLite file (app/state.py); the read side is unchanged. All people, recognition and
engagement data are fictional sample data (provenance "sample"). Request bodies are never logged (privacy P6).

Open privacy questions use the most restrictive option (show less, store less), marked TODO(privacy-Qn):
  Q2 engagement = aggregate job-posting metrics per requisition only; TA gets no engagement.
  Q3 "name visible to HM" consent covers one requisition only.
  Q5 consent is given by the admin persona *simulating* the person, labelled simulated; it sees only person_ref.
  Q6 an open intro request expires after 7 days.
  Q7 at most 3 open intro requests per requisition; only the owning HM sees them (not HR).
  Q8 HR sees a name only after explicit opt-in (recognition_visible_to_hr); no opt-in = label only.
  Q9 status notes are shown to the owner HM and HR only, never to TA.
  Q10 TA sees status history without who moved it and without notes.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from app import reasons, state

router = APIRouter()

STATUSES = ("Draft", "With HR", "Changes requested", "Approved", "Sent to TA", "Posted internally", "Posted",
            "Filled internally")
FINAL = {"Posted", "Filled internally"}
TA_VISIBLE = {"Sent to TA", "Posted"}
EDITABLE = {"Draft", "Changes requested"}       # the owner edits items and HM details only here
# (from, to) -> {who may move it: note required}. API 1.3.0 adds the UI v2 flow; every 1.2 move still works.
MOVES = {("Draft", "With HR"): {"owner": False},
         ("With HR", "Draft"): {"hr": True, "owner": False},          # HR sends back (1.2) or the HM recalls (1.3)
         ("With HR", "Changes requested"): {"hr": True},               # 1.3: HR asks for changes, with a note
         ("Changes requested", "With HR"): {"owner": False},           # 1.3: the HM sends it again
         ("With HR", "Approved"): {"hr": False},
         ("Approved", "Sent to TA"): {"hr": False},
         ("Sent to TA", "Posted"): {"ta": False},
         ("Approved", "Posted internally"): {"hr": False},             # 1.3: employees only
         ("Approved", "Posted"): {"hr": False},                        # 1.3: HR posts externally
         ("Posted internally", "Posted"): {"hr": False},               # 1.3: both (internal first, then public)
         ("Posted internally", "Filled internally"): {"hr": False},    # 1.3: an employee got the role
         ("Draft", "Filled internally"): {"hr": True},
         ("With HR", "Filled internally"): {"hr": True},
         ("Approved", "Filled internally"): {"hr": True}}
ROUTES = ("Internal", "External", "Both")
WORK_TYPES = ("On-site", "Hybrid", "Remote")
DEFAULT_TAG = {"task": "Core", "needed_for_tasks": "Core", "common_for_role": "Optional",
               "company_standard": "Optional", "added_by_user": "Core"}   # docs/ui_v2_plan.md section 5
MAX_ITEMS_PER_KIND = 50
MAX_OPEN_INTROS = 3          # TODO(privacy-Q7): limit not decided; low value = fewer contacts
INTRO_DAYS = 7               # TODO(privacy-Q6): expiry not decided; short = less kept open
ENGAGEMENT_METRICS = ("posting_views", "applications_started", "applications_submitted")  # TODO(privacy-Q2)
CTRL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
COOKIE = "session"
_SECRET = (os.getenv("APP_SESSION_SECRET") or secrets.token_hex(32)).encode()  # per process when unset (demo)
SAMPLE_LABEL = "sample data: fictional people and numbers, not measured"
DEFAULT_ORG = "org-sample"        # the demo has one org; read-side calls without a session use its standard list
MAX_STANDARD = 50


# ---------------------------------------------------------------- plumbing
def db():
    p = state.db_path()
    if not state.exists(p):
        raise HTTPException(503, "app state not set up: python scripts/migrate_app.py && "
                                 "python scripts/seed_sample_app.py")
    c = state.connect(p)
    try:
        yield c
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def read_repo():
    from app.main import repo
    return repo()


def envelope(data, provenance: str):
    return {"taxonomy_version": read_repo().settings()["taxonomy_version"], "provenance": provenance, "data": data}


def sign(user_id: str) -> str:
    return f"{user_id}.{hmac.new(_SECRET, user_id.encode(), hashlib.sha256).hexdigest()}"


def verify(token: str | None) -> str | None:
    if not token or "." not in token:
        return None
    uid = token.rsplit(".", 1)[0]
    return uid if hmac.compare_digest(sign(uid), token) else None


def ts_after(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean(text: str | None, field: str, limit: int) -> str | None:
    if text is None:
        return None
    t = text.strip()
    if CTRL.search(t):
        raise HTTPException(422, f"{field}: control characters are not allowed")
    if len(t) > limit:
        raise HTTPException(422, f"{field}: at most {limit} characters")
    return t or None


def me(request: Request, c: sqlite3.Connection = Depends(db)) -> dict:
    from app import auth
    if auth.mode() == "supabase":            # the gate (app/main.py) verified the token and the approved access row
        a = getattr(request.state, "auth", None)
        if a is None:
            raise HTTPException(401, "not signed in")
        return {"user_id": auth.internal_id(a["sub"]), "org_id": DEFAULT_ORG, "display_name": auth.ROLE_LABEL[a["role"]],
                "roles": {a["role"]}, "person_id": a["person_id"]}
    uid = verify(request.cookies.get(COOKIE))
    row = c.execute("select * from users where user_id = ?", (uid,)).fetchone() if uid else None
    if row is None:
        raise HTTPException(401, "not signed in: POST /session with a demo persona")
    roles = {x[0] for x in c.execute("select role from user_roles where user_id = ?", (uid,))}
    return {"user_id": uid, "org_id": row["org_id"], "display_name": row["display_name"], "roles": roles}


EMP_VISIBLE = {"Posted internally", "Posted"}   # 1.3.0: all the employee persona may see


def staff(u: dict = Depends(me)) -> dict:
    """Every write-side endpoint except the requisition list / read and /users/me: the employee persona gets 403."""
    if "employee" in u["roles"]:
        raise HTTPException(403, "not allowed for the employee persona (posted roles only)")
    return u


def forbid(u: dict, *roles: str):
    if u["roles"] & set(roles):
        raise HTTPException(403, "not allowed for this role")


def load_req(c, u, req_id: str) -> sqlite3.Row:
    """The requisition if the caller may see it, else 404 (existence is not revealed)."""
    x = c.execute("select * from requisitions where req_id = ? and org_id = ?", (req_id, u["org_id"])).fetchone()
    ok = x is not None and (
        ("hr" in u["roles"]) or
        ("hiring_manager" in u["roles"] and x["owner_user_id"] == u["user_id"]) or
        ("ta" in u["roles"] and x["status"] in TA_VISIBLE) or
        ("employee" in u["roles"] and x["status"] in EMP_VISIBLE))
    if not ok:
        raise HTTPException(404, f"unknown requisition {req_id}")
    return x


def is_owner(u, req) -> bool:
    return "hiring_manager" in u["roles"] and req["owner_user_id"] == u["user_id"]


def ref_name(kind: str, ref_id: str) -> str:
    r = read_repo()
    return r.iwas().iwa[ref_id] if kind == "task" else r.skills().skill_name[ref_id]


def req_view(c, u, x, items: bool = True) -> dict:
    out = {"req_id": x["req_id"], "title": x["title"], "role_id": x["role_id"], "seniority": x["seniority"],
           "taxonomy_version": x["taxonomy_version"], "status": x["status"], "row_version": x["row_version"],
           "owned_by_me": x["owner_user_id"] == u["user_id"], "provenance": x["provenance"],
           "created_at": x["created_at"], "updated_at": x["updated_at"],
           "details": json.loads(x["details"]) if x["details"] else {}}
    if items:
        rows = c.execute("select * from requisition_items where req_id = ? order by position", (x["req_id"],))
        out["items"] = [{"kind": i["kind"], "ref_id": i["ref_id"], "name": ref_name(i["kind"], i["ref_id"]),
                         "source": i["source"], "section": i["section"], "reason": i["reason"],
                         "user_note": None if "employee" in u["roles"] else i["user_note"],   # HM's own words
                         "position": i["position"],
                         "tag": i["tag"] or DEFAULT_TAG["task" if i["kind"] == "task" else i["section"]]}
                        for i in rows]
    return out


def check_version(x, row_version: int):
    if x["row_version"] != row_version:
        raise HTTPException(409, f"row_version {row_version} is stale (now {x['row_version']}); reload and retry")


def pinned(x):
    if x["taxonomy_version"] != read_repo().settings()["taxonomy_version"]:
        raise HTTPException(409, f"requisition is pinned to taxonomy_version {x['taxonomy_version']}, not loaded")


def role_and_seniority(role_id: str, seniority: str):
    r = read_repo()
    ro = r.roles()
    ro = ro[ro.role_id == role_id]
    if ro.empty:
        raise HTTPException(422, f"unknown role_id {role_id}")
    rg = ro.role_group.iloc[0]
    if seniority != "all" and seniority not in set(r.cells(rg).seniority):
        raise HTTPException(422, f"unknown seniority {seniority!r} for role {role_id}")
    return rg


# ---------------------------------------------------------------- personas and session (demo login)
class LoginIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=100)


def personas_only():
    """Persona sign-in exists only in AUTH_MODE=personas."""
    from app import auth
    if auth.mode() != "personas":
        raise HTTPException(403, "persona sign-in is off (AUTH_MODE=supabase): sign in with your account")


@router.get("/personas", dependencies=[Depends(personas_only)])
def personas(c: sqlite3.Connection = Depends(db)):
    rows = c.execute("select u.user_id, u.display_name, r.role from users u join user_roles r using (user_id) "
                     "where u.provenance = 'sample' order by u.user_id").fetchall()
    return envelope([dict(x) for x in rows], "sample")


@router.post("/session", dependencies=[Depends(personas_only)])
def login(body: LoginIn, response: Response, c: sqlite3.Connection = Depends(db)):
    if c.execute("select 1 from users where user_id = ?", (body.user_id,)).fetchone() is None:
        raise HTTPException(422, "unknown persona")
    response.set_cookie(COOKIE, sign(body.user_id), httponly=True, samesite="lax")
    return envelope({"user_id": body.user_id}, "sample")


@router.delete("/session")
def logout(response: Response):
    response.delete_cookie(COOKIE)
    return envelope({}, "sample")


@router.get("/users/me")
def users_me(u: dict = Depends(me)):
    return envelope({**u, "roles": sorted(u["roles"])}, "sample")


# ---------------------------------------------------------------- requisitions (drafts)
class Offer(BaseModel):
    model_config = {"extra": "forbid"}
    loc: str = Field(min_length=1, max_length=100, description="location")
    type: Literal[WORK_TYPES]
    min: int | None = Field(default=None, ge=0, le=10_000_000,
                            description="salary range, whole currency units per year; give both or neither")
    max: int | None = Field(default=None, ge=0, le=10_000_000)


class DetailsIn(BaseModel):
    """1.3.0: requisition details. The owning HM sets experience, education and route (Draft or Changes requested);
    HR sets the offer (With HR, Approved or Posted internally). A field left out stays as it is; null clears it."""
    model_config = {"extra": "forbid"}
    row_version: int
    experience: str | None = Field(None, max_length=100)
    education: str | None = Field(None, max_length=200)
    route: Literal[ROUTES] | None = None
    offer: Offer | None = None


class ReqIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    role_id: str = Field(min_length=1, max_length=100)
    seniority: str = Field("all", min_length=1, max_length=50)


class ReqPatch(BaseModel):
    row_version: int
    title: str | None = Field(None, min_length=1, max_length=200)
    seniority: str | None = Field(None, min_length=1, max_length=50)


class ItemIn(BaseModel):
    kind: Literal["task", "skill"]
    ref_id: str = Field(min_length=1, max_length=100)
    source: Literal["posting_data", "company_standard", "added_by_user"]
    tag: Literal["Core", "Optional"] | None = Field(None, description="1.3.0: the HM's Core / Optional choice; "
                                                    "omitted = the section's default")
    user_note: str | None = Field(None, max_length=300, description="The user's own text about this item (optional).")
    reason: str | None = Field(None, max_length=300, deprecated=True,
                               description="Deprecated alias of user_note (API 1.0.0 input). Stored as user_note; "
                                           "in responses, reason is the API's sentence.")

    def old_reason(self) -> str | None:
        """The deprecated input field, read without pydantic's DeprecationWarning (meant for API clients)."""
        return self.__dict__.get("reason")

    def note(self) -> str | None:
        """user_note, else the deprecated reason alias."""
        return self.user_note if self.user_note is not None else self.old_reason()


class ItemsIn(BaseModel):
    row_version: int
    items: list[ItemIn] = Field(max_length=2 * MAX_ITEMS_PER_KIND)


@router.post("/requisitions", status_code=201)
def create_req(body: ReqIn, u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    if "hiring_manager" not in u["roles"]:
        raise HTTPException(403, "only a hiring manager creates requisitions")
    title = clean(body.title, "title", 200)
    if not title:
        raise HTTPException(422, "title: empty")
    role_and_seniority(body.role_id, body.seniority)
    rid, t = str(uuid.uuid4()), state.now()
    c.execute("insert into requisitions (req_id, org_id, owner_user_id, title, role_id, seniority, taxonomy_version, "
              "status, row_version, provenance, created_at, updated_at) values (?,?,?,?,?,?,?,?,?,?,?,?)",
              (rid, u["org_id"], u["user_id"], title, body.role_id, body.seniority,
               read_repo().settings()["taxonomy_version"], "Draft", 1, "user", t, t))
    # the org's company standard list, copied now: later admin edits apply to new drafts only
    std = [x[0] for x in c.execute("select skill_id from org_standard_skills where org_id = ? order by position",
                                   (u["org_id"],))]
    c.executemany(INSERT_ITEM, [(str(uuid.uuid4()), rid, "skill", s, "company_standard", "company_standard",
                                 reasons.company_standard(), None, i, DEFAULT_TAG["company_standard"])
                                for i, s in enumerate(std)])
    c.commit()
    return envelope(req_view(c, u, load_req(c, u, rid)), "app_state")


@router.get("/requisitions")
def list_reqs(u: dict = Depends(me), c: sqlite3.Connection = Depends(db)):
    """One query for any number of rows (2026-12-06; it was one lookup per row). Same visibility as load_req."""
    ta, emp = sorted(TA_VISIBLE), sorted(EMP_VISIBLE)
    rows = c.execute(
        "select * from requisitions where org_id = ? and (? or (? and owner_user_id = ?) or "
        f"(? and status in ({','.join('?' * len(ta))})) or (? and status in ({','.join('?' * len(emp))}))) "
        "order by created_at, req_id",
        (u["org_id"], "hr" in u["roles"], "hiring_manager" in u["roles"], u["user_id"], "ta" in u["roles"], *ta,
         "employee" in u["roles"], *emp))
    return envelope([req_view(c, u, x, items=False) for x in rows], "app_state")


@router.get("/requisitions/{req_id}")
def get_req(req_id: str, u: dict = Depends(me), c: sqlite3.Connection = Depends(db)):
    return envelope(req_view(c, u, load_req(c, u, req_id)), "app_state")


INSERT_ITEM = ("insert into requisition_items (item_id, req_id, kind, ref_id, source, section, reason, user_note, "
               "position, tag) values (?,?,?,?,?,?,?,?,?,?)")


def draft_standard(c, req_id) -> list[str]:
    """The company standard skills this draft got when it was created (they cannot be removed)."""
    return [x[0] for x in c.execute("select ref_id from requisition_items where req_id = ? and kind = 'skill' and "
                                    "source = 'company_standard' order by position", (req_id,))]


def editable(c, u, req_id):
    x = load_req(c, u, req_id)
    if not is_owner(u, x):
        raise HTTPException(403, "only the owning hiring manager edits a requisition")
    if x["status"] not in EDITABLE:
        raise HTTPException(409, f"status {x['status']!r}: tasks and skills change only in Draft or Changes requested")
    pinned(x)
    return x


@router.patch("/requisitions/{req_id}")
def patch_req(req_id: str, body: ReqPatch, u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    x = editable(c, u, req_id)
    check_version(x, body.row_version)
    title = clean(body.title, "title", 200) if body.title is not None else x["title"]
    if not title:
        raise HTTPException(422, "title: empty")
    sen = body.seniority or x["seniority"]
    if sen != x["seniority"]:
        role_and_seniority(x["role_id"], sen)
        if c.execute("select 1 from requisition_items where req_id = ? and source != 'company_standard'",
                     (req_id,)).fetchone():
            raise HTTPException(422, "seniority changes only while the requisition has no items "
                                     "(company standard items do not count)")
    c.execute("update requisitions set title = ?, seniority = ?, row_version = row_version + 1, updated_at = ? "
              "where req_id = ?", (title, sen, state.now(), req_id))
    c.commit()
    return envelope(req_view(c, u, load_req(c, u, req_id)), "app_state")


HM_DETAILS = ("experience", "education", "route")
HR_DETAILS = ("offer",)
OFFER_STATUSES = {"With HR", "Approved", "Posted internally"}


@router.patch("/requisitions/{req_id}/details")
def patch_details(req_id: str, body: DetailsIn, u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    """1.3.0: experience, education, route (owning HM, Draft or Changes requested) and offer (HR, With HR, Approved or
    Posted internally). Stored as one JSON object on the requisition."""
    x = load_req(c, u, req_id)
    sent = body.model_fields_set - {"row_version"}
    if not sent:
        raise HTTPException(422, "send at least one of experience, education, route, offer")
    hm_part, hr_part = sent & set(HM_DETAILS), sent & set(HR_DETAILS)
    if hm_part:
        if not is_owner(u, x):
            raise HTTPException(403, f"{', '.join(sorted(hm_part))}: only the owning hiring manager sets these")
        if x["status"] not in EDITABLE:
            raise HTTPException(409, f"status {x['status']!r}: experience, education and route change only in Draft "
                                     "or Changes requested")
    if hr_part:
        if "hr" not in u["roles"]:
            raise HTTPException(403, "offer: only HR sets the offer")
        if x["status"] not in OFFER_STATUSES:
            raise HTTPException(409, f"status {x['status']!r}: the offer changes only in With HR, Approved or "
                                     "Posted internally")
    check_version(x, body.row_version)
    d = json.loads(x["details"]) if x["details"] else {}
    for k in sorted(sent):
        v = getattr(body, k)
        if k in ("experience", "education") and v is not None:
            v = clean(v, k, 100 if k == "experience" else 200)
        if k == "offer" and v is not None:
            if (v.min is None) != (v.max is None):
                raise HTTPException(422, "offer: give both min and max, or neither")
            if v.min is not None and v.max < v.min:
                raise HTTPException(422, "offer: max is below min")
            v = {"loc": clean(v.loc, "offer.loc", 100), "type": v.type, "min": v.min, "max": v.max}
            if not v["loc"]:
                raise HTTPException(422, "offer.loc: empty")
        if v is None or v == "":
            d.pop(k, None)
        else:
            d[k] = v
    c.execute("update requisitions set details = ?, row_version = row_version + 1, updated_at = ? where req_id = ?",
              (json.dumps(d, ensure_ascii=False, sort_keys=True) if d else None, state.now(), req_id))
    c.commit()
    return envelope(req_view(c, u, load_req(c, u, req_id)), "app_state")


@router.put("/requisitions/{req_id}/items")
def put_items(req_id: str, body: ItemsIn, u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    from app.main import SuggestIn, boolish, requirements_suggest
    x = editable(c, u, req_id)
    check_version(x, body.row_version)
    r = read_repo()
    rg = role_and_seniority(x["role_id"], x["seniority"])
    seen, n = set(), {"task": 0, "skill": 0}
    for i, it in enumerate(body.items):
        if (it.kind, it.ref_id) in seen:
            raise HTTPException(422, f"items[{i}]: duplicate {it.kind} {it.ref_id}")
        seen.add((it.kind, it.ref_id))
        n[it.kind] += 1
        if n[it.kind] > MAX_ITEMS_PER_KIND:
            raise HTTPException(422, f"at most {MAX_ITEMS_PER_KIND} items of kind {it.kind}")
        known = r.iwas().index if it.kind == "task" else r.skills().index
        if it.ref_id not in known:
            raise HTTPException(422, f"items[{i}]: unknown {it.kind} {it.ref_id} in taxonomy_version "
                                     f"{x['taxonomy_version']}")
        if it.user_note is not None and it.old_reason() is not None and it.user_note != it.old_reason():
            raise HTTPException(422, f"items[{i}]: send user_note only (reason is its deprecated alias)")
        clean(it.note(), f"items[{i}].user_note", 300)
    std = draft_standard(c, req_id)
    for i, it in enumerate(body.items):
        if it.source == "company_standard" and (it.kind != "skill" or it.ref_id not in std):
            raise HTTPException(422, f"items[{i}]: {it.kind} {it.ref_id} is not on this draft's company standard list")
    tasks = [it.ref_id for it in body.items if it.kind == "task"]
    st = r.role_group_stats(rg, x["seniority"])
    role_groups = set(st.get("iwa_id", []))
    common_groups = set(st.iwa_id[st.also_common.map(lambda v: boolish(v) is True)]) if len(st) else set()
    sec = requirements_suggest(SuggestIn(role_id=x["role_id"], seniority=x["seniority"], iwa_ids=tasks,
                                         company_standard=std), r)["data"]
    need = {s["skill_id"]: s["reason"] for s in sec["needed_for_tasks"]}
    common = {s["skill_id"]: s["reason"] for s in sec["common_for_role"]}
    rows, kept = [], set()
    for i, it in enumerate(body.items):
        section, source = None, it.source
        if it.kind == "task":
            if it.source == "posting_data" and it.ref_id not in role_groups:
                raise HTTPException(422, f"items[{i}]: task group {it.ref_id} is not in the posting data of this role")
            why = (reasons.task_group(rg, it.ref_id in common_groups) if it.source == "posting_data"
                   else reasons.added_by_user())
        elif it.ref_id in std:                      # precedence: company standard wins over every other section
            section, source, why = "company_standard", "company_standard", reasons.company_standard()
            kept.add(it.ref_id)
        elif it.source == "posting_data":
            section = "needed_for_tasks" if it.ref_id in need else "common_for_role" if it.ref_id in common else None
            if section is None:
                raise HTTPException(422, f"items[{i}]: skill {it.ref_id} is not in a posting-data section for "
                                         "these tasks; use source added_by_user")
            why = need.get(it.ref_id) or common[it.ref_id]
        else:
            section, why = "added_by_user", reasons.added_by_user()
        tag = it.tag or DEFAULT_TAG["task" if it.kind == "task" else section]
        rows.append([str(uuid.uuid4()), req_id, it.kind, it.ref_id, source, section, why,
                     clean(it.note(), "user_note", 300), tag])
    # company standard items the list left out stay on the draft (the HM cannot remove them)
    rows += [[str(uuid.uuid4()), req_id, "skill", s, "company_standard", "company_standard",
              reasons.company_standard(), None, DEFAULT_TAG["company_standard"]] for s in std if s not in kept]
    c.execute("delete from requisition_items where req_id = ?", (req_id,))
    c.executemany(INSERT_ITEM, [tuple(x[:8] + [pos, x[8]]) for pos, x in enumerate(rows)])
    c.execute("update requisitions set row_version = row_version + 1, updated_at = ? where req_id = ?",
              (state.now(), req_id))
    c.commit()
    return envelope(req_view(c, u, load_req(c, u, req_id)), "app_state")


# ---------------------------------------------------------------- status transitions
class MoveIn(BaseModel):
    to: Literal[STATUSES]
    row_version: int
    note: str | None = Field(None, max_length=500)


@router.post("/requisitions/{req_id}/transitions")
def move(req_id: str, body: MoveIn, u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    x = load_req(c, u, req_id)
    rule = MOVES.get((x["status"], body.to))
    if rule is None:
        raise HTTPException(409, f"move {x['status']!r} -> {body.to!r} is not allowed")
    mine = [w for w in rule if (is_owner(u, x) if w == "owner" else w in u["roles"])]
    if not mine:
        raise HTTPException(403, f"move {x['status']!r} -> {body.to!r} is for {' or '.join(rule)}")
    note_needed = rule[mine[0]]
    note = clean(body.note, "note", 500)
    if note_needed and not note:
        raise HTTPException(422, f"move {x['status']!r} -> {body.to!r} needs a note")
    check_version(x, body.row_version)
    t = state.now()
    c.execute("update requisitions set status = ?, row_version = row_version + 1, updated_at = ? where req_id = ?",
              (body.to, t, req_id))
    seq = c.execute("select coalesce(max(seq), 0) + 1 from requisition_status_log where req_id = ?",
                    (req_id,)).fetchone()[0]
    c.execute("insert into requisition_status_log values (?,?,?,?,?,?,?,?)",
              (str(uuid.uuid4()), req_id, seq, x["status"], body.to, u["user_id"], note, t))
    c.commit()
    return envelope(req_view(c, u, load_req(c, u, req_id), items=False), "app_state")


@router.get("/requisitions/{req_id}/history")
def history(req_id: str, u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    load_req(c, u, req_id)
    rows = c.execute("select l.*, u.display_name from requisition_status_log l join users u on u.user_id = l.by_user_id "
                     "where req_id = ? order by seq", (req_id,)).fetchall()
    ta_only = "ta" in u["roles"] and not (u["roles"] & {"hr", "hiring_manager"})
    out = []
    for x in rows:
        if ta_only:   # TODO(privacy-Q10) and TODO(privacy-Q9): TA sees no names and no notes
            if x["to_status"] in TA_VISIBLE:
                out.append({"from": x["from_status"], "to": x["to_status"], "at": x["at"]})
        else:
            out.append({"from": x["from_status"], "to": x["to_status"], "at": x["at"], "by": x["display_name"],
                        "note": x["note"]})
    return envelope(out, "app_state")


# ---------------------------------------------------------------- sample recognition and candidates
def recognition_req(c, u, req_id):
    forbid(u, "ta", "admin")            # P1: TA never gets recognition data
    x = load_req(c, u, req_id)
    refs =c.execute("select kind, ref_id from requisition_items where req_id = ? order by position",
                     (req_id,)).fetchall()
    return x, [(k, r_) for k, r_ in refs]


def events_for(c, org_id, refs):
    skills = [r_ for k, r_ in refs if k == "skill"]
    tasks = [r_ for k, r_ in refs if k == "task"]
    if not skills and not tasks:
        return []
    q = ("select e.person_ref, e.skill_id, e.iwa_id from recognition_events e join people p using (person_ref) "
         "where p.org_id = ? and (e.skill_id in ({}) or e.iwa_id in ({}))").format(
        ",".join("?" * len(skills)) or "null", ",".join("?" * len(tasks)) or "null")
    return c.execute(q, (org_id, *skills, *tasks)).fetchall()


@router.get("/recognition/summary")
def recognition_summary(req: str = Query(..., max_length=100), u: dict = Depends(staff),
                        c: sqlite3.Connection = Depends(db)):
    _, refs = recognition_req(c, u, req)
    ev = events_for(c, u["org_id"], refs)
    out = []
    for k, r_ in refs:
        hit = [e for e in ev if (e["skill_id"] if k == "skill" else e["iwa_id"]) == r_]
        out.append({"kind": k, "ref_id": r_, "name": ref_name(k, r_), "recognitions": len(hit),
                    "people": len({e["person_ref"] for e in hit})})
    return envelope({"label": SAMPLE_LABEL, "items": out}, "sample")


def consented(c, person_ref, scope, req_id=None) -> bool:
    q = "select 1 from consent where person_ref = ? and scope = ? and withdrawn_at is null and "
    q += "req_id = ?" if req_id else "req_id is null"
    return c.execute(q, (person_ref, scope, *([req_id] if req_id else []))).fetchone() is not None


def name_visible(c, u, person_ref, req_id) -> bool:
    if "hiring_manager" in u["roles"] and consented(c, person_ref, "name_visible_to_hm", req_id):  # TODO(privacy-Q3)
        return True
    if "hr" in u["roles"] and consented(c, person_ref, "recognition_visible_to_hr"):                # TODO(privacy-Q8)
        return True
    return False


def person_name(c, person_ref):
    return c.execute("select display_name from people where person_ref = ?", (person_ref,)).fetchone()[0]


@router.get("/candidates")
def candidates(req: str = Query(..., max_length=100), u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    x, refs = recognition_req(c, u, req)
    ev = events_for(c, u["org_id"], refs)
    score = {}
    for e in ev:
        key = ("skill", e["skill_id"]) if e["skill_id"] and ("skill", e["skill_id"]) in refs else ("task", e["iwa_id"])
        score.setdefault(e["person_ref"], {}).setdefault(key, 0)
        score[e["person_ref"]][key] += 1
    top = sorted(score, key=lambda p: (-sum(score[p].values()), p))[:3]
    labels = dict(c.execute("select person_ref, label from candidate_labels where req_id = ?", (req,)).fetchall())
    used = set(labels.values())
    for p in top:                          # stable label per person and requisition
        if p not in labels:
            lab = next(f"Candidate {ch}" for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if f"Candidate {ch}" not in used)
            c.execute("insert into candidate_labels values (?,?,?,?)", (req, lab, p, state.now()))
            labels[p], used = lab, used | {lab}
    c.commit()
    out = []
    for p in top:
        best = sorted(score[p].items(), key=lambda kv: (-kv[1], kv[0]))[:3]
        item = {"candidate_label": labels[p],
                "reasons": [f"recognised for {ref_name(k, r_)}, {n} time{'s' if n > 1 else ''}" for (k, r_), n in best]}
        if name_visible(c, u, p, req):
            item["name"] = person_name(c, p)
        out.append(item)
    return envelope({"label": SAMPLE_LABEL, "candidates": out}, "sample")


# ---------------------------------------------------------------- intro requests and consent
class IntroIn(BaseModel):
    req_id: str = Field(min_length=1, max_length=100)
    candidate_label: str = Field(pattern=r"^Candidate [A-Z]$")


class RespondIn(BaseModel):
    decision: Literal["consent", "decline"]


class WithdrawIn(BaseModel):
    person_ref: str = Field(min_length=1, max_length=50)
    scope: Literal["recognition_visible_to_hr", "name_visible_to_hm"]
    req_id: str | None = Field(None, max_length=100)


def intro_status(x) -> str:
    return "expired" if x["status"] == "requested" and x["expires_at"] < state.now() else x["status"]


def intro_view(c, u, x) -> dict:
    lab = c.execute("select label from candidate_labels where req_id = ? and person_ref = ?",
                    (x["req_id"], x["person_ref"])).fetchone()
    out = {"intro_id": x["intro_id"], "req_id": x["req_id"], "candidate_label": lab[0] if lab else None,
           "status": intro_status(x), "created_at": x["created_at"], "expires_at": x["expires_at"]}
    if name_visible(c, u, x["person_ref"], x["req_id"]):
        out["name"] = person_name(c, x["person_ref"])
    return out


@router.post("/intro-requests", status_code=201)
def create_intro(body: IntroIn, u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    forbid(u, "ta")
    if "hiring_manager" not in u["roles"]:
        raise HTTPException(403, "only the owning hiring manager requests an intro")
    x = load_req(c, u, body.req_id)
    if not is_owner(u, x):
        raise HTTPException(403, "only the owning hiring manager requests an intro")
    if x["status"] in FINAL:
        raise HTTPException(409, f"status {x['status']!r} is final")
    p = c.execute("select person_ref from candidate_labels where req_id = ? and label = ?",
                  (body.req_id, body.candidate_label)).fetchone()
    if p is None:
        raise HTTPException(422, f"unknown {body.candidate_label} for this requisition (open /candidates first)")
    rows = c.execute("select * from intro_requests where req_id = ?", (body.req_id,)).fetchall()
    open_ = [r_ for r_ in rows if intro_status(r_) == "requested"]
    if any(r_["person_ref"] == p[0] for r_ in open_):
        raise HTTPException(409, f"an intro request for {body.candidate_label} is already open")
    if consented(c, p[0], "name_visible_to_hm", body.req_id):      # after a withdrawal a new request is allowed
        raise HTTPException(409, f"{body.candidate_label} already consented")
    if len(open_) >= MAX_OPEN_INTROS:
        raise HTTPException(409, f"at most {MAX_OPEN_INTROS} open intro requests per requisition")
    # an expired-on-read row still holds status 'requested' (unique index): close it before the new one
    c.execute("update intro_requests set status = 'expired' where req_id = ? and person_ref = ? and "
              "status = 'requested' and expires_at < ?", (body.req_id, p[0], state.now()))
    iid = str(uuid.uuid4())
    c.execute("insert into intro_requests values (?,?,?,?,?,?,?,?)",
              (iid, body.req_id, p[0], u["user_id"], "requested", state.now(), None, ts_after(INTRO_DAYS)))
    c.commit()
    return envelope(intro_view(c, u, c.execute("select * from intro_requests where intro_id = ?", (iid,)).fetchone()),
                    "sample")


@router.get("/intro-requests")
def list_intros(req: str = Query(..., max_length=100), u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    forbid(u, "ta", "admin")
    x = load_req(c, u, req)
    if not is_owner(u, x):                          # TODO(privacy-Q7): HR does not see the HM's intro requests
        raise HTTPException(403, "only the owning hiring manager sees intro requests")
    rows = c.execute("select * from intro_requests where req_id = ? order by created_at, intro_id", (req,)).fetchall()
    return envelope([intro_view(c, u, r_) for r_ in rows], "sample")


@router.get("/intro-requests/pending")
def pending_intros(u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    """Admin persona acting as the person (demo only, labelled simulated). TODO(privacy-Q5)."""
    if "admin" not in u["roles"]:
        raise HTTPException(403, "admin persona only (simulates the person)")
    rows = c.execute("select i.*, r.title, r.role_id from intro_requests i join requisitions r using (req_id) "
                     "where r.org_id = ? order by i.created_at, i.intro_id", (u["org_id"],)).fetchall()
    out = [{"intro_id": x["intro_id"], "person_ref": x["person_ref"], "req_title": x["title"], "role_id": x["role_id"],
            "expires_at": x["expires_at"], "simulated": True} for x in rows if intro_status(x) == "requested"]
    return envelope(out, "sample")


@router.post("/intro-requests/{intro_id}/respond")
def respond(intro_id: str, body: RespondIn, u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    if "admin" not in u["roles"]:                   # TODO(privacy-Q5): simulated consent, admin persona only
        raise HTTPException(403, "admin persona only (simulates the person)")
    x = c.execute("select i.* from intro_requests i join requisitions r using (req_id) where intro_id = ? and "
                  "r.org_id = ?", (intro_id, u["org_id"])).fetchone()
    if x is None:
        raise HTTPException(404, f"unknown intro request {intro_id}")
    if intro_status(x) != "requested":
        raise HTTPException(409, f"intro request is {intro_status(x)}")
    t = state.now()
    status = "consented" if body.decision == "consent" else "declined"
    c.execute("update intro_requests set status = ?, decided_at = ? where intro_id = ?", (status, t, intro_id))
    if status == "consented":                       # TODO(privacy-Q3): consent scoped to this requisition only
        c.execute("insert into consent values (?,?,?,?,?,?,?)", (str(uuid.uuid4()), x["person_ref"],
                  "name_visible_to_hm", x["req_id"], t, None, "simulated_person"))
    c.commit()
    return envelope({"intro_id": intro_id, "status": status, "simulated": True}, "sample")


@router.post("/consent/withdraw")
def withdraw(body: WithdrawIn, u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    if "admin" not in u["roles"]:                   # TODO(privacy-Q5)
        raise HTTPException(403, "admin persona only (simulates the person)")
    q = ("update consent set withdrawn_at = ? where person_ref = ? and scope = ? and withdrawn_at is null and "
         "person_ref in (select person_ref from people where org_id = ?) and ")
    q += "req_id = ?" if body.req_id else "req_id is null"
    n = c.execute(q, (state.now(), body.person_ref, body.scope, u["org_id"], *([body.req_id] if body.req_id else []))
                  ).rowcount
    if n == 0:
        raise HTTPException(404, "no active consent to withdraw")
    c.commit()
    return envelope({"withdrawn": n, "simulated": True}, "sample")


# ---------------------------------------------------------------- sample engagement
@router.get("/engagement")
def engagement(req: str = Query(..., max_length=100), u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    forbid(u, "ta", "admin")                        # TODO(privacy-Q2): TA gets no engagement data
    load_req(c, u, req)
    rows = c.execute("select metric, period, value from engagement_metrics where req_id = ? order by metric, period",
                     (req,)).fetchall()
    data = {m: [{"period": x["period"], "value": x["value"]} for x in rows if x["metric"] == m] or "Pending"
            for m in ENGAGEMENT_METRICS}
    return envelope({"label": SAMPLE_LABEL, "metrics": data}, "sample")


# ---------------------------------------------------------------- company standard list (API v1.1.0)
class StandardsIn(BaseModel):
    skill_ids: list[str] = Field(max_length=MAX_STANDARD)


def standards_view(c, org_id: str) -> dict:
    r = read_repo()
    rows = c.execute("select skill_id, position, updated_at from org_standard_skills where org_id = ? "
                     "order by position", (org_id,)).fetchall()
    sk = r.skills()
    return {"org_id": org_id,
            "skills": [{"skill_id": x["skill_id"], "name": sk.skill_name[x["skill_id"]],
                        "esco_id": sk.esco_id[x["skill_id"]] or None, "position": x["position"]} for x in rows],
            "updated_at": max((x["updated_at"] for x in rows), default=None),
            "applies_to": "new drafts only; existing drafts keep the list they got when created"}


@router.get("/org/standards")
def get_standards(u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    return envelope(standards_view(c, u["org_id"]), "app_state")


@router.put("/org/standards")
def put_standards(body: StandardsIn, u: dict = Depends(staff), c: sqlite3.Connection = Depends(db)):
    if "admin" not in u["roles"]:
        raise HTTPException(403, "only the admin changes the company standard list")
    known = read_repo().skills().index
    for i, s in enumerate(body.skill_ids):
        if s not in known:
            raise HTTPException(422, f"skill_ids[{i}]: unknown skill {s}")
    if len(set(body.skill_ids)) != len(body.skill_ids):
        raise HTTPException(422, "skill_ids: duplicate skill")
    t = state.now()
    c.execute("delete from org_standard_skills where org_id = ?", (u["org_id"],))
    c.executemany("insert into org_standard_skills values (?,?,?,?,?)",
                  [(u["org_id"], s, i, u["user_id"], t) for i, s in enumerate(body.skill_ids)])
    c.commit()
    return envelope(standards_view(c, u["org_id"]), "app_state")
