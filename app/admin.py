"""Admin: access approval (AUTH_MODE=supabase, branch auth-approval). Admin-only, enforced here: the caller must be an
approved user with role admin. The admin role cannot be given here: the first admin is made once by
scripts/create_first_admin.py, and no other way exists. Free: no paid calls."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import auth
from app.write import DEFAULT_ORG, db, envelope, me

router = APIRouter(prefix="/admin", tags=["admin"])
GRANTABLE = ("hiring_manager", "hr", "employee")          # never "admin" (create_first_admin.py only)


def admin_only(u: dict = Depends(me)) -> dict:
    if auth.mode() != "supabase":
        raise HTTPException(404, "access approval exists only in AUTH_MODE=supabase")
    if "admin" not in u["roles"]:
        raise HTTPException(403, "admin only")
    return u


class GrantIn(BaseModel):
    model_config = {"extra": "forbid"}
    role: Literal[GRANTABLE]
    person_id: str | None = Field(default=None, max_length=20, description="her sample person (employees only)")


def check_grant(body: GrantIn) -> str | None:
    if body.role == "employee":
        if not body.person_id or not auth.PERSON.match(body.person_id):
            raise HTTPException(422, "an employee needs person_id like p1 (her sample people)")
        return body.person_id
    if body.person_id:
        raise HTTPException(422, "person_id is for employees only")
    return None


def target(c, auth_user_id: str, u: dict):
    if auth.internal_id(auth_user_id) == u["user_id"]:
        raise HTTPException(409, "you cannot change your own access")
    row = auth.access_row(c, auth_user_id)
    if row is None:
        raise HTTPException(404, "unknown user")
    if row["role"] == "admin":
        raise HTTPException(409, "the admin account is changed only with scripts/create_first_admin.py")
    return row


def view(r, emails: dict) -> dict:
    return {"auth_user_id": r["auth_user_id"], "email": emails.get(r["auth_user_id"]), "status": r["status"],
            "role": r["role"], "person_id": r["person_id"], "created_at": str(r["created_at"]),
            "approved_at": str(r["approved_at"]) if r["approved_at"] else None}


@router.get("/users")
def list_users(status: Literal["pending", "approved", "revoked"] | None = None, u: dict = Depends(admin_only),
               c=Depends(db)):
    q = "select * from user_access" + (" where status = ?" if status else "") + " order by created_at, auth_user_id"
    rows = c.execute(q, (status,) if status else ()).fetchall()
    emails = auth.emails_for(c, [r["auth_user_id"] for r in rows])
    return envelope([view(r, emails) for r in rows], "app_state")


@router.post("/users/{auth_user_id}/approve")
def approve(auth_user_id: str, body: GrantIn, u: dict = Depends(admin_only), c=Depends(db)):
    row = target(c, auth_user_id, u)
    if row["status"] != "pending":
        raise HTTPException(409, f"user is {row['status']}, not pending")
    return grant(c, auth_user_id, body, u)


@router.post("/users/{auth_user_id}/role")
def change_role(auth_user_id: str, body: GrantIn, u: dict = Depends(admin_only), c=Depends(db)):
    row = target(c, auth_user_id, u)
    if row["status"] == "pending":
        raise HTTPException(409, "approve the user first")
    return grant(c, auth_user_id, body, u)          # also re-approves a revoked user with the new role


def grant(c, auth_user_id, body, u):
    person = check_grant(body)
    c.execute("update user_access set status = 'approved', role = ?, person_id = ?, approved_by = ?, approved_at = ? "
              "where auth_user_id = ?", (body.role, person, u["user_id"].removeprefix("auth:"), auth.now(),
                                         auth_user_id))
    auth.sync_internal_user(c, auth_user_id, body.role, DEFAULT_ORG)
    c.commit()
    r = auth.access_row(c, auth_user_id)
    return envelope(view(r, auth.emails_for(c, [auth_user_id])), "app_state")


@router.post("/users/{auth_user_id}/revoke")
def revoke(auth_user_id: str, u: dict = Depends(admin_only), c=Depends(db)):
    target(c, auth_user_id, u)
    c.execute("update user_access set status = 'revoked' where auth_user_id = ?", (auth_user_id,))
    c.commit()
    r = auth.access_row(c, auth_user_id)
    return envelope(view(r, auth.emails_for(c, [auth_user_id])), "app_state")


@router.delete("/users/{auth_user_id}")
def delete_user(auth_user_id: str, u: dict = Depends(admin_only), c=Depends(db)):
    """Delete completely: the access row and the Supabase Auth user. The internal user row (role label only, no
    personal data) stays when it owns requisitions; its roles are removed so it can never act again."""
    target(c, auth_user_id, u)
    c.execute("delete from user_access where auth_user_id = ?", (auth_user_id,))
    c.execute("delete from user_roles where user_id = ?", (auth.internal_id(auth_user_id),))
    auth.delete_auth_user(c, auth_user_id)
    c.commit()
    return envelope({"deleted": auth_user_id}, "app_state")
