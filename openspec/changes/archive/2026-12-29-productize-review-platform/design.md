# Design

## Context

- `auto-review/prbot.py` is one script that works on one repository per process: its settings, its paths and its GitHub
  sign-in are module globals. It keeps the state of a repository in `data/<owner>__<name>/state.json`. The review must
  not change. [Q11]
- Around it are a systemd timer (`prbot.py cycle`), a SQLite file for statistics and settings, and
  `dashboard/server.py` with one HTML page. This change replaces all of them. [desc][Q15]
- The product serves one company on one server. The proxy of the server gives HTTPS. [Q2][Q20]

## Goals / Non-Goals

**Goals:**

- One source of truth for the queue, the records, the accounts and the settings: PostgreSQL. [Q18]
- The review code stays a separate program with a small, tested connection to the server. [Q11]
- An API that the later frontend can use without changes of the server. [Q14]

**Non-Goals:**

- Several servers or several review workers at one time. [Q2]
- A choice of the framework of the frontend. It comes with the design. [Q1]

## Decisions

### 1. Layout of the monorepo

```
apps/api/        FastAPI server, taskiq worker and scheduler (one Python package, `platform_api`)
apps/web/        place for the frontend: only a README now
auto-review/     the reviewer, stays where it is
deploy/          Dockerfile, compose.yaml, .env.example
tests/           existing tests of the reviewer
pyproject.toml   uv workspace and the pytest settings for all tests
```

- `auto-review/` does not move, so its history, its rules files and its tests stay valid. A move to `packages/` gives
  nothing now. [Q11][Q14]
- One image serves the API, the worker and the scheduler with different commands. Three images would hold the same
  packages. [Q9]

### 2. The server starts the reviewer as a process

A new file `auto-review/bridge.py` imports `prbot` in a fresh process with `PRBOT_REPO` set and speaks JSON lines.
[Q11]

| Command | Result |
|---|---|
| `bridge.py repos` | the repositories of the App [Q11] |
| `bridge.py select [<number>]` | the open pull requests with title, author, head, draft, `reviewed`, and whether a rule skips it [Q11] |
| `bridge.py run <number> --attempt <n> [--asked]` | events while it runs, then the result or the error [Q11] |
| `bridge.py recover <number>` | the published review of the commit, when GitHub has one [Q11] |
| `bridge.py status <number> error <text>` | sets the commit status [Q11] |

- A process for each run is necessary, because `prbot` keeps its settings in globals, and because a cancel must stop
  the reviewer and its `claude` process at once. An import into the worker would allow neither. [Q7][Q11]
- `prbot.py` changes only at its edges: it reports steps, log lines and results to a listener; it reads the team leads'
  settings from a JSON file instead of SQLite; its selection rules are callable for one pull request. The SQLite code,
  `slot`, `cycle` and `report` go away. `review`, `work`, `tick` and `status` stay for the tests and for work by hand.
  [Q10][Q11]
- `--attempt` sets the count in `state.json` before the run, so the server decides about the count and the reviewer
  still sets the status `error` at the third attempt. [Q7]

### 3. The database is the queue, taskiq carries the work

- The table `reviews` holds every review with its state. Redis holds only messages of taskiq, so an empty Redis loses
  nothing. [Q18][Q19]
- `dispatch` runs after every change of the queue and every 5 seconds in the worker. It takes a PostgreSQL advisory
  lock, counts the running reviews, picks the next allowed rows, sets them to `running` and sends `run_review(id)`
  through taskiq. [Q19]
- Order: `requested_at` first (nulls last), then `queued_at`, then `id`. `not_before` holds the quiet time and the retry
  pause. A partial unique index allows one row in `waiting` and one in `running` for a pull request, which covers
  parallel events. The follow-up of a commit that arrives during a review waits until the running row ends. [Q7]
- `run_review` acknowledges its message on receipt and starts only when the row is `running` and has no `claimed_at`.
  The default of taskiq (acknowledge at the end, claim again after 10 minutes) would start a long review twice. [Q19]
- The scheduler of taskiq starts `sweep` every 15 minutes; the worker also starts it once at its start. [Q5]

An alternative was a queue only in Redis. It was rejected, because the list, the order, a cancel and a restart need
the full state in one place. [Q7]

### 4. Cancel and publish cannot overlap

- Before it publishes, the reviewer reports `publishing` and waits for the answer `go` or `stop`. The worker answers `go`
  only when it could set `publishing_at` in a row without `cancel_requested_at`. The API sets `cancel_requested_at` only
  in a row without `publishing_at`. One of the two wins in the database. [Q7]
- A cancel of a running review: the worker sees the flag within 2 seconds, sends TERM to the process group, KILL after 5
  seconds, and sets the status `error` through `bridge.py status`. [Q7]

### 5. Restart

- A running review writes `heartbeat_at` every 15 seconds. At its start the worker takes every `running` row as
  interrupted, because only one worker exists. A row with a heartbeat older than 2 minutes counts as interrupted too.
  [Q7]
- With attempts left the row goes back to `waiting`. The existing code of the reviewer finds a review that GitHub has
  already. After the third attempt `bridge.py recover` decides between `done` and `failed`. [Q7]

### 6. Events of GitHub

- `POST /webhooks/github` checks the HMAC-SHA256 signature over the raw body, saves the event in `github_events` (the
  delivery id is unique) and answers 202. A taskiq task then runs `bridge.py select <number>` and changes the queue. An
  event that was saved but not handled is picked up by the 5-second loop. [Q5][Q6]
- The rules that select a pull request stay in the reviewer. The server adds only what it knows better: the
  cancelled commit, the count of attempts, the quiet time and whether the repository is on. [Q7][Q11]

### 7. Accounts and sessions

- Passwords are hashed with Argon2id. A session is a random token in a cookie (`HttpOnly`, `Secure`, `SameSite=Lax`); the
  database holds its SHA-256. A block or a new password deletes the rows of the sessions, which a signed token could not
  do. [Q3][Q13]
- Every changing request needs an `Origin` equal to the public address. Otherwise the answer is 403. The webhook is
  excluded, because its signature protects it. [Q3]
- Wrong sign-ins are rows of `sign_in_failures` by lower-case login, so the limit survives a restart. [Q3]
- `python -m platform_api create-user <login>` creates an account and asks for the password. [Q3]
- FastAPI has no user module. A ready-made package would bring registration by e-mail and roles, which nobody asked for.
  [Q3][Q17]

### 8. Settings

- `common_settings` and `repository_settings` hold one JSON value for each key. Before a run the worker writes both into
  a temporary JSON file and gives its path to the reviewer, which merges it at the two new places of the order.
  [Q7][Q21]
- The approval settings are not in the list of accepted keys, so the API cannot save them. [Q8]
- The server file `config.local.json` is mounted read-only. [Q8]

### 9. API

- Everything is under `/api/v1`, except `/webhooks/github` and `/health`. The OpenAPI description needs a sign-in. The
  frontend can generate its types from it later. [Q14]
- An error has the form `{"error": {"text": "...", "field": "..."}}`. [Q14]

### 10. Database changes

- SQLAlchemy models with Alembic. The API container runs `alembic upgrade head` in one transaction before it listens;
  the worker and the scheduler wait for the current version. PostgreSQL can roll back structure changes, so a failed
  update leaves the database as it was. [Q9][Q18]

### 11. Containers

- `compose.yaml` has `api`, `worker`, `scheduler`, `postgres` and `redis`, all with `restart: unless-stopped`. Only `api`
  publishes a port, on `127.0.0.1`. Volumes hold the database and the data of the reviewer. [Q9][Q20]
- `claude` signs in with the long-lived token of `claude setup-token` from `.env`. The key of the App is a read-only
  mounted file. [Q9]

### 12. Tests

- The tests start their own PostgreSQL (`pixeltable-pgserver`) and Redis (`redislite`) from Python packages. Both were
  tried on this machine: PostgreSQL 16.15 and Redis 6.2.14 start without Docker. Each test run gets its own database.
  [Q16]
- GitHub and the model are stubs: the stubs of `tests/support.py` for the reviewer, and a stub `bridge.py` for the
  server. One test runs the real `bridge.py` with stub programs `gh` and `claude`, so that the connection itself is
  tested. [Q12][Q16]
- A test of the containers runs only where Docker is installed. [Q9]

## Risks / Trade-offs

- [There is no page until the new interface is built] → `README.md` shows the most important calls of the API: queue,
  request, cancel. [Q15]
- [A cancel in the short time between `go` and the answer of GitHub gets the text "published already", although GitHub
  can still refuse] → the attempt then fails and the review waits again, so a second cancel works. [Q7]
- [The status `error` of a cancelled review can block a merge under branch protection] → a repeat or a new commit
  replaces it. [Q7]
- [One worker is a single point of failure] → the health check shows it, and the container starts again by itself. [Q9]
- [Records grow without a limit] → indexes on repository and time keep the lists fast. [Q22]
- [Docker is not installed on the development machine] → the test of the containers must run on a machine with Docker
  before the first installation. [Q9]

## Migration Plan

1. Stop and disable the systemd units of the prototype. [Q9]
2. Fill in `.env` and `config.local.json`, start the containers and create the first account. [Q3][Q9]
3. Set the webhook address and the webhook secret in the GitHub App and switch on the events for pull requests and
   installations. [Q5]
4. Way back: stop the containers, check out the last commit of the prototype and enable its units. Its data folder was
   not changed. [Q10]

## Assumptions & Open Questions

- Python 3.13 in the image, `uv` for the packages. [assumption]
- The `github_events` rows are deleted 30 days after they were handled. They are technical data and not part of the
  records. [assumption]
- The product has one worker process with up to 10 reviews, the highest value of `max_parallel`. [assumption]
