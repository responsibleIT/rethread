"""Participant REST API. No account, no identity: a join code in, a session token out."""

from fastapi import APIRouter, HTTPException, status

from app.api.deps import Manager, http_error
from app.runtime.manager import SessionError
from app.schemas.api import Joined, JoinInfo, JoinRequest

router = APIRouter(prefix="/api/join", tags=["participant"])


@router.get("/{join_code}")
def join_info(join_code: str, manager: Manager) -> JoinInfo:
    try:
        session = manager.by_code(join_code)
    except SessionError as e:
        raise http_error(e) from None
    return JoinInfo(
        phase=session.phase.value,
        storage_mode=manager.settings.storage_mode,
        stores_messages=manager.settings.store_messages,
    )


@router.post("/{join_code}", status_code=status.HTTP_201_CREATED)
async def join(join_code: str, body: JoinRequest, manager: Manager) -> Joined:
    if not body.consent:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Consent is required to join")
    try:
        _, participant = await manager.join(join_code)
    except SessionError as e:
        raise http_error(e) from None
    return Joined(token=participant.token, pseudonym=participant.pseudonym)
