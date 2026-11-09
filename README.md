# Rethread

A discussion tool for facilitated workshops, in which a classifier may comment on a message
before it is sent. Read [doc/meta/OVERVIEW.md](doc/meta/OVERVIEW.md) first: it defines the vocabulary and the
rules this code follows. [doc/meta/CLASSIFIER.md](doc/meta/CLASSIFIER.md) covers the classifier.

## Layout

```
backend/                 FastAPI. Single process; live room state is in memory.
  app/classifier/        The classifier contract, the copy set, the prompt (prompts/), and
                         the backends: scripted, rule_based, litellm.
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
cp .env.example .env                        # One settings file, at the root
docker compose up -d db                     # Postgres

cd backend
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

`compose.yaml` is the production-shaped base (no database port, storage and debug off unless
`.env` says so). On a laptop Docker also loads `compose.override.yaml` automatically, which
opens the database port, makes the app reachable from phones on the network and turns storage
on. The server's `.env` sets `COMPOSE_FILE=compose.yaml` so the override never applies there.

## Deploying

On one EC2 instance, everything in Docker with nginx and Let's Encrypt in front: see
[doc/meta/DEPLOY.md](doc/meta/DEPLOY.md). The `deploy/` folder holds the nginx templates, the
server's `.env` template with `init-env.sh`, `deploy.sh` (refuses to run half configured or
during a live round, backs up, deploys a version), the certificate scripts and `backup.sh`.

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

## Choosing the classifier

One environment variable, `CLASSIFIER_BACKEND` (or `RETHREAD_BACKEND`):

| Value | What it does |
|---|---|
| `rule_based` | Fixed patterns. The default. No network. |
| `scripted` | Flags only planted phrases. Deterministic, for rehearsals and demos. |
| `litellm` | The model, through the HvA proxy. Needs `RETHREAD_PROXY_KEY`. |

For `litellm`, put the key in `.env` at the project root, never in code or a committed file.
That one file is read both by Docker and by the backend run directly. `LLM_MODEL`,
`LLM_API_BASE`, `LLM_TEMPERATURE` and `LLM_JSON_MODE` are optional; see `.env.example`. The app refuses to start on `litellm`
without a key, rather than failing open on every message. Per message, anything that goes
wrong (timeout, proxy error, output off the contract) fails open and the reason is recorded.

Before relying on the model, probe the proxy for model ids, JSON mode and real latency:

```sh
cd backend && uv run python -m app.classifier.probe --runs 20
```

Read the slowest line, not the median. With a key set, `uv run pytest` also runs a live check
that the same message gets the same verdict twice.

The test cases in `backend/eval/` and the examples in the prompts contain hostile messages on
purpose: insults, sweeping claims and fallacies written to check that the classifier catches
them, next to civil messages it must leave alone. They are invented for testing; none comes
from a participant.

The classifier also sees the room's last `CONTEXT_MESSAGES` messages (default 5; 0 turns it
off). To compare settings, replay the fixed cases in `backend/eval/context_cases.json`:

```sh
cd backend && uv run python -m app.classifier.harness --n 0 5 --csv out.csv
```

To judge prompt versions on real messages rather than on cases written to fit them, export the
stored development messages to a sheet, have someone label them, then score versions:

```sh
cd backend && uv run python -m app.classifier.labelling export     # eval/private/labelling.csv
cd backend && uv run python -m app.classifier.labelling score --prompts v9 v10
```

The sheet holds participants' messages; `eval/private/` is ignored by git.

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
- The facilitator's written observations (the column exists on `sessions`).
- The session operating token, so a running session does not depend on the identity provider.

## Licence

MIT, see `LICENSE`.
