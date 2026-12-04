"""Stand-in for S2-IAM (identity, roles and data scope).

The real ticket will replace get_principal with token verification. Keeping the
stub in one module means the API only depends on two things: an actor id and a
set of permission codes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from fastapi import Depends, HTTPException, Request

HEADER_ACTOR_ID = "X-Actor-Id"
HEADER_PERMISSIONS = "X-Actor-Permissions"
HEADER_ORG_ID = "X-Org-Id"


@dataclass(frozen=True)
class Principal:
    actor_id: str
    permissions: frozenset = field(default_factory=frozenset)
    org_id: str | None = None


def get_principal(request: Request) -> Principal:
    actor_id = request.headers.get(HEADER_ACTOR_ID)
    if not actor_id:
        raise HTTPException(status_code=401, detail="actor identity is required")
    raw_permissions = request.headers.get(HEADER_PERMISSIONS) or ""
    permissions = frozenset(
        part.strip() for part in raw_permissions.split(",") if part.strip()
    )
    return Principal(
        actor_id=actor_id,
        permissions=permissions,
        org_id=request.headers.get(HEADER_ORG_ID),
    )


def permission_dependency(code: str):
    """Build a dependency that enforces one permission code."""

    def dependency(principal: Principal = Depends(get_principal)) -> Principal:
        if code not in principal.permissions:
            raise HTTPException(
                status_code=403, detail="missing permission: " + code
            )
        return principal

    return dependency
