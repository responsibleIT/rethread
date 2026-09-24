from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.db.history import HistoryRepository
from app.db.topics import TopicRepository
from app.runtime.manager import SessionError, SessionManager


def get_manager(request: Request) -> SessionManager:
    return request.app.state.manager


def get_topics(request: Request) -> TopicRepository:
    return request.app.state.topics


def get_history(request: Request) -> HistoryRepository:
    return request.app.state.history


def http_error(error: SessionError) -> HTTPException:
    code = status.HTTP_404_NOT_FOUND if error.code == "not_found" else status.HTTP_409_CONFLICT
    return HTTPException(code, detail={"code": error.code, "detail": error.detail})


Manager = Annotated[SessionManager, Depends(get_manager)]
Topics = Annotated[TopicRepository, Depends(get_topics)]
History = Annotated[HistoryRepository, Depends(get_history)]
