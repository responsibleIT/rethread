"""Facilitator console REST API. Every route requires staff authentication."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import History, Manager, Topics, http_error
from app.auth.staff import require_staff
from app.domain.models import TopicSnapshot
from app.runtime import views
from app.runtime.manager import SessionError
from app.schemas.api import (
    AssistRequest,
    FrozenConfig,
    SessionCreated,
    SessionDetail,
    SessionSummary,
    StartRequest,
    TopicIn,
    TopicOut,
)
from app.schemas.events import ConsoleState

router = APIRouter(prefix="/api/staff", tags=["staff"], dependencies=[Depends(require_staff)])


@router.get("/config")
def frozen_config(manager: Manager) -> FrozenConfig:
    return manager.frozen_config()


# ---- Topic library -----------------------------------------------------------------------


@router.get("/topics")
async def list_topics(topics: Topics) -> list[TopicOut]:
    return [TopicOut.model_validate(t, from_attributes=True) for t in await topics.list()]


@router.post("/topics", status_code=status.HTTP_201_CREATED)
async def create_topic(body: TopicIn, topics: Topics) -> TopicOut:
    return TopicOut.model_validate(await topics.create(body), from_attributes=True)


@router.put("/topics/{topic_id}")
async def update_topic(topic_id: int, body: TopicIn, topics: Topics) -> TopicOut:
    topic = await topics.update(topic_id, body)
    if topic is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such topic")
    return TopicOut.model_validate(topic, from_attributes=True)


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_topic(topic_id: int, topics: Topics) -> None:
    if not await topics.delete(topic_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such topic")


# ---- Sessions ----------------------------------------------------------------------------


@router.get("/sessions")
def list_sessions(manager: Manager) -> list[ConsoleState]:
    return [
        views.console_state(s, manager.reveal(s.id), manager.debug_feed(s.id))
        for s in manager.list_sessions()
    ]


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
async def create_session(manager: Manager) -> SessionCreated:
    session = await manager.create_session()
    return SessionCreated(id=session.id, join_code=session.join_code)


@router.get("/sessions/{session_id}")
def get_session(session_id: str, manager: Manager) -> ConsoleState:
    try:
        session = manager.get(session_id)
    except SessionError as e:
        raise http_error(e) from None
    return views.console_state(session, manager.reveal(session.id), manager.debug_feed(session.id))


@router.post("/sessions/{session_id}/start")
async def start_session(
    session_id: str,
    body: StartRequest,
    manager: Manager,
    topics: Topics,
) -> ConsoleState:
    topic = await topics.get(body.topic_id)
    if topic is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such topic")
    # Frozen onto the session: later library edits never rewrite what people read.
    snapshot = TopicSnapshot(topic.id, topic.title, topic.proposition, topic.context)
    try:
        session = await manager.start(
            session_id,
            snapshot,
            pairs=body.pairs,
            char_cap=body.char_cap,
            messages_per_person=body.messages_per_person,
            round_seconds=body.round_seconds,
        )
    except SessionError as e:
        raise http_error(e) from None
    return views.console_state(session, manager.reveal(session.id), manager.debug_feed(session.id))


@router.post("/sessions/{session_id}/assist", status_code=status.HTTP_204_NO_CONTENT)
async def set_assist(session_id: str, body: AssistRequest, manager: Manager) -> None:
    try:
        await manager.set_assist(session_id, body.on)
    except SessionError as e:
        raise http_error(e) from None


@router.post("/sessions/{session_id}/end", status_code=status.HTTP_204_NO_CONTENT)
async def end_round(session_id: str, manager: Manager) -> None:
    try:
        await manager.end_round(session_id)
    except SessionError as e:
        raise http_error(e) from None


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def close_session(session_id: str, manager: Manager) -> None:
    try:
        await manager.close(session_id)
    except SessionError as e:
        raise http_error(e) from None


# ---- History (read from the database) ----------------------------------------------------


@router.get("/history")
async def list_history(history: History, manager: Manager) -> list[SessionSummary]:
    return await history.list(manager.live_ids())


@router.get("/history/{session_id}")
async def get_history(session_id: str, history: History, manager: Manager) -> SessionDetail:
    detail = await history.get(session_id, manager.live_ids())
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such session")
    return detail
