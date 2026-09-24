# Rethread

A discussion tool for facilitated workshops, in which a classifier may comment on a message
before it is sent. Read [doc/meta/OVERVIEW.md](doc/meta/OVERVIEW.md) first: it defines the vocabulary and the
rules this code follows.

## Layout

```
backend/                 FastAPI. Single process; live room state is in memory.
  app/classifier/        The classifier contract, the copy set, and the backends
                         (scripted, rule_based; litellm next).
  app/domain/            Pure logic: models, allocation, the check (fail open), decision rows.
  app/runtime/           The live session: send path, clock, reveal; socket hub; snapshots.
  app/api/               REST routers (staff, participant) and the three socket endpoints.
  app/auth/staff.py      Staff authentication. The one place Keycloak will plug in.
  app/db/                Tables, the decision log recorder, the topic library.
  migrations/            Alembic.
  tests/

frontend/                React + TypeScript + Vite. One app, three surfaces.
  src/shared/            Generated API types, HTTP client, reconnecting socket, shared UI.
  src/surfaces/participant/   The phone: consent, lobby, thread, composer, card, reveal.
  src/surfaces/facilitator/   The console: topic library, start, clock, room counts, reveal.
  src/surfaces/screen/        The projector: QR, topic, clock, pooled reveal. Read-only.
```

Surfaces do not import from each other. Anything shared lives in `src/shared/`.

## Running locally

```sh
docker compose up -d db                     # Postgres

cd backend
cp .env.example .env
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload        # http://localhost:8000

cd frontend
npm install
npm run dev                                 # http://localhost:5173, proxies /api and /ws
```

Then open `/console` (staff token from `STAFF_TOKEN`), add a topic, create a session, and join
from phones on the same network via the QR code. `/screen/<code>` is the room screen.

The whole thing as it will ship: `docker compose up --build`, then http://localhost:8000.

## Looking inside the database

Bytebase runs as an opt-in compose service, reachable from this machine only:

```sh
docker compose --profile tools up -d bytebase   # http://localhost:8080
```

On first start, create the local admin account, then add an instance: PostgreSQL, host `db`,
port `5432`, user `rethread`, password `rethread`, database `rethread`. Stop it with
`docker compose stop bytebase`. With `STORE_MESSAGES` on, what it shows includes participants'
message text, so keep it off shared screens.

## Checks

```sh
cd backend && uv run pytest && uv run ruff check .
cd frontend && npm run build && npm run lint
```

## Changing the API

Types on the client are generated, never hand-written. After changing a schema in
`backend/app/schemas/`, run `npm run gen:api` in `frontend/` and commit the regenerated
`src/shared/api/schema.d.ts`. Socket events are included in the OpenAPI schema for this purpose.

After changing a table in `backend/app/db/tables.py`:

```sh
uv run alembic revision --autogenerate -m "what changed"
```

## Adding a classifier backend

Implement the `Classifier` protocol in `backend/app/classifier/base.py` (an async
`check(text) -> Verdict`) and register it in `factory.py`. The backend picks a line id from
`copy_set.py`; it never writes copy. Everything else (timeouts, fail open, span checks, the
threshold, the one-card rule) is handled by `app/domain/check.py` and applies to every backend.

## Operational constraints

- **One process, one worker.** A second replica splits the rooms.
- **No restarts during a session.** A restart ends the round.
- The load balancer needs sticky sessions, WebSocket support and a long idle timeout.
- Never log message text. Nothing in the code does; keep it that way.

## Not built yet

- Keycloak login. `STAFF_TOKEN` stands in for it behind `app/auth/staff.py`.
- The `litellm` classifier backend.
- The facilitator's written observations (the column exists on `sessions`).
- The session operating token, so a running session does not depend on the identity provider.
