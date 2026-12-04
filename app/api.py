"""HTTP surface: contact change history, cursor paginated."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app import history, iam
from app.models import Contact
from app.tracking import HISTORY_ROUTE, OBJECT_TYPE_CONTACT, PERMISSION_CRM_CONTACT_READ

router = APIRouter()

read_permission = iam.permission_dependency(PERMISSION_CRM_CONTACT_READ)


def get_session(request: Request):
    factory = request.app.state.session_factory
    session = factory()
    try:
        yield session
    finally:
        session.close()


def _load_contact(session, contact_id) -> Contact:
    contact = session.execute(
        select(Contact).where(
            Contact.id == contact_id, Contact.deleted_at.is_(None)
        )
    ).scalars().first()
    if contact is None:
        raise HTTPException(status_code=404, detail="contact not found")
    return contact


@router.get(HISTORY_ROUTE)
def get_contact_history(
    contact_id: uuid.UUID,
    limit: int = Query(
        history.DEFAULT_LIMIT,
        ge=1,
        le=history.MAX_LIMIT,
        description="page size, capped at " + str(history.MAX_LIMIT),
    ),
    cursor: str | None = Query(None, description="opaque cursor from next_cursor"),
    session=Depends(get_session),
    principal: iam.Principal = Depends(read_permission),
):
    _load_contact(session, contact_id)
    try:
        page = history.list_object_history(
            session, OBJECT_TYPE_CONTACT, contact_id, limit=limit, cursor=cursor
        )
    except history.HistoryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except history.LeakyHistoryPayload:
        return JSONResponse(
            status_code=500,
            content={"detail": "history row failed the masking invariant"},
        )
    return page
