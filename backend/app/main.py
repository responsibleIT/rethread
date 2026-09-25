"""Application factory."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic.json_schema import models_json_schema

from app.api import participant, sockets, staff
from app.classifier import build_classifier, build_coach
from app.config import Settings, get_settings
from app.db.engine import make_engine, make_sessionmaker
from app.db.history import HistoryRepository
from app.db.recorder import Recorder
from app.db.topics import TopicRepository
from app.logging import configure_logging
from app.runtime.hub import Hub
from app.runtime.manager import SessionManager
from app.schemas import events

log = logging.getLogger("rethread")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()
        engine = make_engine(settings.database_url)
        sessionmaker = make_sessionmaker(engine)
        classifier = build_classifier(settings)
        recorder = Recorder(sessionmaker)
        app.state.topics = TopicRepository(sessionmaker)
        app.state.history = HistoryRepository(sessionmaker, recorder)
        app.state.manager = SessionManager(
            settings, classifier, recorder, Hub(), coach=build_coach(settings)
        )
        # Announce the storage mode, so the promise and the behaviour are visible together.
        log.warning(
            "storage mode: %s (STORE_PARTICIPANTS=%s, STORE_MESSAGES=%s); classifier: %s",
            settings.storage_mode,
            settings.store_participants,
            settings.store_messages,
            classifier.name,
        )
        if settings.debug_console or settings.debug_force_arm:
            log.warning(
                "DEBUG MODE: DEBUG_CONSOLE=%s DEBUG_FORCE_ARM=%s. Not for real sessions.",
                settings.debug_console,
                settings.debug_force_arm,
            )
        if not settings.staff_token:
            log.warning("STAFF_TOKEN is unset: the facilitator console is closed")
        yield
        await app.state.manager.shutdown()
        await engine.dispose()

    app = FastAPI(title="Rethread", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.include_router(staff.router)
    app.include_router(participant.router)
    app.include_router(sockets.router)

    @app.get("/api/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.openapi = lambda: _openapi(app)
    if settings.frontend_dist:
        _serve_frontend(app, Path(settings.frontend_dist))
    return app


def _openapi(app: FastAPI) -> dict:
    """The REST schema plus the socket events, so client types can be generated for both."""
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    event_models = [
        events.RoomState,
        events.MessagePosted,
        events.CardShown,
        events.ClockTick,
        events.BudgetUpdated,
        events.TypingUpdated,
        events.PresenceUpdated,
        events.RoundEnded,
        events.AssistOff,
        events.ErrorEvent,
        events.ConsoleState,
        events.DebugCheckAdded,
        events.ScreenState,
        events.Join,
        events.SendMessage,
        events.CardDecision,
        events.Contest,
        events.Typing,
    ]
    _, defs = models_json_schema(
        [(m, "serialization") for m in event_models],
        ref_template="#/components/schemas/{model}",
    )
    schema.setdefault("components", {}).setdefault("schemas", {}).update(defs["$defs"])
    app.openapi_schema = schema
    return schema


def _serve_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built single-page app. No Node server in production."""
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
    index = dist / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(dist.resolve()):
            return FileResponse(candidate)
        return FileResponse(index)


app = create_app()
