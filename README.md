# PR review platform

Reviews the pull requests of every repository a GitHub App is installed on. Claude Code only reads the code. Only the
script `auto-review/prbot.py` writes to GitHub: one review with line comments and suggestions, and a commit status.

GitHub tells the server about new pull requests and commits. A queue starts the reviews, and a timer finds what the
events missed. Team leads sign in to see the queue, the reviews and the statistics, and to change the settings. The
server gives out the web interface for this, and it offers everything as an [API](#the-api) too.

Developers whose repository the bot reviews: open `/guide` on the server of the bot. It is a short guide with films, and
it needs no account. All details are in [the guide for developers](docs/for-developers.md).

## What is here

| Path | What it is |
|---|---|
| `apps/api/` | The server: the API, the review worker and the scheduler |
| `apps/web/` | The web interface: the pages for the team leads, and the guide for developers at `/guide` |
| `auto-review/prbot.py`, `auto-review/bridge.py` | The reviewer, and its connection to the server |
| `auto-review/config.json` | Common settings |
| `auto-review/config.local.example.json` | Template of the settings of one server |
| `auto-review/INSTRUCTIONS.md`, `RE-REVIEW.md`, `CHECKLIST.md` | Review rules, the same for every project |
| `auto-review/projects/EXAMPLE.md` | Template of extra review rules of one project (optional) |
| `docs/for-developers.md` | The guide for the developers whose repository the bot reviews |
| `deploy/` | The containers: `Dockerfile`, `compose.yaml` and `.env.example` |
| `tests/`, `apps/api/tests/` | Tests of the reviewer and of the server |
| `e2e/` | Tests of the whole product in a browser |

Not in git: `deploy/.env`, `auto-review/config.local.json`, `auto-review/projects/<owner>__<name>.md` and the App's
private key.

## Install

The server needs Docker with Compose, and a proxy that gives HTTPS. Use Docker Engine 28 or newer: with an older one,
machines in the same network can reach a port that is open only on `127.0.0.1`. Docker must start with the machine
(`sudo systemctl enable docker`); then the product does too.

Run all commands from the root of this repository.

1. Create the [GitHub App](#the-github-app) and set up the [proxy](#the-proxy).
2. Put the private key of the App where only the user with the id 1000 can read it. The containers run as this user.

   ```
   sudo install -D -o 1000 -m 400 <downloaded key>.pem /etc/pr-review/app.pem
   ```

3. Create the settings, and fill in `deploy/.env`. The file explains each setting.

   ```
   install -m 600 deploy/.env.example deploy/.env
   ```

   `claude setup-token` makes the sign-in token of the model. Run it on any computer with Claude Code.
4. Create the file of the settings that only the server can change. It can be empty at first, but it must exist:

   ```
   echo '{}' > auto-review/config.local.json
   ```

   `auto-review/config.local.example.json` shows what it can hold. Leave `github_app` and `claude_config_dir` out: they
   would be stronger than `deploy/.env`.
5. Start the product. This is also the command after each change of `deploy/.env`.

   ```
   docker compose -f deploy/compose.yaml up -d --build
   ```

6. Check it. The answer comes within 2 minutes: `{"database":"ok","queue":"ok","worker":"ok"}`.

   ```
   curl http://127.0.0.1:8000/health
   ```

7. Create the first account. The command asks for the password, which has at least 12 characters.

   ```
   docker compose -f deploy/compose.yaml exec api python -m platform_api create-user <login>
   ```

When something does not work, `docker compose -f deploy/compose.yaml logs api worker scheduler` says why. A missing
setting or a missing key file stops the start, and the message names it.

`/health` needs no sign-in, so a monitoring program can ask it. It answers 503 when a part does not work.

## The GitHub App

Create it under Settings → Developer settings → GitHub Apps.

- Webhook: active, with the URL `https://<your address>/webhooks/github`. Its secret is `GITHUB_WEBHOOK_SECRET`.
- Repository permissions: Contents read, Metadata read, Pull requests read and write, Commit statuses read and write.
  Checks read is needed for a private repository with `approve_needs_ci`.
- Events: Pull request. GitHub sends the events about installations without a choice.
- Private key: create one and download it.

The page of the App shows the App ID. Under Advanced it shows each delivered event with the answer of the server: 202
is correct.

## The proxy

The product listens only on `127.0.0.1`, port 8000 (`LOCAL_PORT` changes it). The proxy of the server gives HTTPS and
passes all requests on. `PUBLIC_URL` is its address. An event of GitHub can have 25 MB, and the proxy must not change
its body or its headers.

Caddy needs no more than this:

```
reviews.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

nginx accepts only 1 MB without `client_max_body_size`:

```
server {
    listen 443 ssl;
    server_name reviews.example.com;
    ssl_certificate     /etc/letsencrypt/live/reviews.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/reviews.example.com/privkey.pem;
    client_max_body_size 25m;
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_read_timeout 180s;  # some answers wait for GitHub
    }
}
```

## Update

```
git pull
docker compose -f deploy/compose.yaml up -d --build
```

The new version changes the structure of the database by itself. When this fails, the server does not start and the
database stays as it was. Make a backup before an update: an older version cannot use the database of a newer one.
A review that the update interrupts starts again.

## Backup

The database holds the accounts, the settings of the team leads, the queue and all records.

```
(umask 077; docker compose -f deploy/compose.yaml exec -T postgres pg_dump -U platform -Fc platform > platform.dump)
```

To restore it, use the version of the product that made the backup, or a newer one. This replaces all present data:

```
docker compose -f deploy/compose.yaml stop api worker scheduler
docker compose -f deploy/compose.yaml exec -T postgres dropdb -U platform --force platform
docker compose -f deploy/compose.yaml exec -T postgres createdb -U platform platform
docker compose -f deploy/compose.yaml exec -T postgres pg_restore -U platform -d platform --exit-on-error < platform.dump
docker compose -f deploy/compose.yaml up -d
```

Keep a copy of `deploy/.env`, `auto-review/config.local.json`, `auto-review/projects/` and the private key too. The
volume `reviewer` holds clones and what the reviewer remembers of each pull request. Without it the next review of a
pull request does not know the findings of the last one; nothing else is lost.

`docker compose -f deploy/compose.yaml down` keeps the data. With `--volumes` it deletes all of it.

The first start sets the password of the database. To change it later, run this, then change `deploy/.env` and start the
product again:

```
docker compose -f deploy/compose.yaml exec postgres psql -U platform -c '\password'
```

## The API

All of it is under `/api/v1`. Every request needs the session cookie of a sign-in. Every request that changes something
also needs the header `Origin` with the public address. An error has the form
`{"error": {"text": "...", "field": ...}}`.

```
URL=https://reviews.example.com
api() { curl -sS -b cookies.txt -H "Origin: $URL" -H 'Content-Type: application/json' "$@"; echo; }
umask 077  # nobody else may read the cookie

# Sign in. The cookie comes into cookies.txt.
api -c cookies.txt "$URL/api/v1/session" -d '{"login": "anna", "password": "..."}'

# The queue: what runs, what waits and what failed. `id` is the number of a review.
api "$URL/api/v1/queue"

# Ask for a review of a pull request
api "$URL/api/v1/reviews" -d '{"repository": "owner/name", "number": 7}'

# Put a waiting review before all others
api -X POST "$URL/api/v1/reviews/<id>/move-to-front"

# Cancel a review, or repeat a finished one
api -X POST "$URL/api/v1/reviews/<id>/cancel"
api -X POST "$URL/api/v1/reviews/<id>/repeat"

# One review in full
api "$URL/api/v1/reviews/<id>"

# Turn a repository off, or on again
api -X POST "$URL/api/v1/repositories/owner/name/turn-off"
api -X POST "$URL/api/v1/repositories/owner/name/turn-on"

# Create an account for another team lead
api "$URL/api/v1/accounts" -d '{"login": "boris", "password": "..."}'

# Sign out
api -X DELETE "$URL/api/v1/session"
```

There are also `pull-requests`, `statistics`, `log`, `settings` and more. The description of all calls is at
`/api/v1/openapi.json`; it needs a sign-in too.

## Add a repository

Install the GitHub App on the repository. That is all.

- The reviewer looks only at pull requests opened after the installation. Ask for a review of an older one through the
  API.
- `skip_repos` in the server's settings lists repositories to leave alone (`*` matches any text). A team lead can also
  turn a repository off through the API.
- `"discover": false` turns this off. Then the reviewer works on the repositories under `repos` in
  `auto-review/config.local.json`.

## Rules of a project

The reviewer reads `AGENTS.md` and `CLAUDE.md` from the default branch of the reviewed repository and uses them as the
project's rules. A pull request cannot change the rules of its own review. `context_files` in the settings names other
files; `context_max_lines` (500) limits their size.

`auto-review/projects/<owner>__<name>.md` is optional: rules that the project's own files do not have.

## Settings

Later ones win:

1. `auto-review/config.json`: common settings. A change needs a new image: run the start command again.
2. `auto-review/config.local.json`: this server.
3. What the team leads set for all repositories through the API: `max_parallel`, `quiet_minutes`, `max_findings`,
   `min_confidence`, `language`, `model`, `effort` and `skip_titles`.
4. `.pr-review.json` on the default branch of a reviewed repository: what its team sets for itself. Only `language`,
   `skip_drafts`, `skip_titles`, `skip_base_branches`, `skip_head_branches`, `skip_authors`, `skip_labels`,
   `diff_ignore`, `context_files`, `max_findings`, `min_confidence` and `quiet_minutes` are accepted. The file is read
   again every 15 minutes.
5. What the team leads set for one repository through the API: the same settings as in `.pr-review.json`.
6. `repos` in `auto-review/config.local.json`: what the server says about one repository.

The rules of automatic approval are only in the files of the server. The API shows them and cannot change them.

`max_parallel` (2) is the number of reviews that run at one time, over all repositories. The reviews of one repository
run one after the other.

After a change of `auto-review/config.local.json` run `docker compose -f deploy/compose.yaml restart api worker`: many
editors write a new file, and a running container still sees the old one.

## Tests

The tests need [uv](https://docs.astral.sh/uv/) and `git`. They start their own PostgreSQL and Redis, and GitHub and
the model are stubs.

```
uv run pytest apps/api/tests/test_health.py  # one file
uv run pytest                                # all tests
```

One test in `apps/api/tests/test_installation.py` builds and starts the real containers, under a name of its own. It is
skipped where Docker is not installed. Run it before the first installation.

The tests of the web interface need Node.js 22 with npm. `apps/web/README.md` describes them.

```
npm --prefix apps/web ci                            # once, and after a change of the packages
npm --prefix apps/web test -- src/app/shell.test.tsx  # one file, with a path relative to apps/web
npm --prefix apps/web run check                     # types, linter and build
```

The tests in `e2e/` open the real pages in Chromium. They build the web interface and start the product on port 8917, as
in [Development without Docker](#development-without-docker), with stubs of GitHub and the model.

**They delete all data of the product in the database of `DEV_DATABASE_URL`.** Stop your own development server first,
because it uses the same database. An empty value (`DEV_DATABASE_URL= npx playwright test`) takes an embedded database.

```
npm --prefix apps/web ci          # once, and after a change of the packages
cd e2e
npm ci                            # once, and after a change of the packages
npx playwright install chromium   # once
npx playwright test session management queue  # all tests
npx playwright test queue         # one file
npx playwright show-trace <file>  # what happened in a failed test, from test-results/
```

`screens.spec.ts` is not a test of behaviour. `npx playwright test screens` saves an image of each screen into the folder
`build-web-interface-screens` of the system's temporary folder, to compare with the approved ones.

### CI

GitHub runs all tests after each push, also the one that starts the real containers: `.github/workflows/ci.yml`. Its jobs
run at the same time: the Python tests in four parts, the web interface, the containers and the browser tests.

- A new push to the same branch stops the older run, but not on `main`.
- A new test file needs no change of the workflow.
- `screens.spec.ts` does not run there, because only a person can compare its images.
- When a browser test fails, the run keeps its output and images for 7 days in `browser-tests`. For a trace, run the test
  on your own machine.

## Development without Docker

This starts the API, the worker and the scheduler with [uv](https://docs.astral.sh/uv/). It is for development and
browser tests, not for a server.

```
uv run python apps/api/dev.py
```

Check it at http://127.0.0.1:8000/health. The answer 200 comes after some seconds. Ctrl+C or the signal TERM stops
everything. `--port` changes the port.

GitHub and the model are stubs. So no review reaches GitHub, and no model is asked. Redis is embedded.

`DEV_DATABASE_URL` is the address of a PostgreSQL database. Put it into the environment or into the file
`apps/api/.env`, which is not in git:

```
DEV_DATABASE_URL=postgresql://platform:<password>@db.example.com:5432/platform_dev
```

The port must be 5432. Write special characters of the password in their encoded form, for example `%40` for `@`. Use a
database that no other application uses. Without an address an embedded database starts, and its data is gone at the
end. An empty value in the environment (`DEV_DATABASE_URL= uv run ...`) does the same when the file exists.

- `--account <login>` creates an account with the password from the environment variable `DEV_PASSWORD`. An account that
  exists stays as it is.
- `--empty` first deletes all data of the product in this database. It refuses a database that holds other tables.
- `--reviewer-folder <path>` is the folder of the stub. The files in it say what GitHub and the model answer, see
  `apps/api/tests/worker_support.py`.

The API also gives out the web interface, after `npm --prefix apps/web ci` and `npm --prefix apps/web run build`.
`docker compose` needs neither: the image builds it. `apps/web/README.md` describes the development server, which shows
a change of the pages at once.

## The prototype, and the way back to it

The prototype was a timer and a page of statistics, without containers. Its history is not moved. Stop it before you
start the product, because both would review the same pull requests:

```
systemctl --user disable --now pr-review-bot.timer pr-review-dashboard.service
pgrep -af prbot.py  # wait until no review runs any more
mv auto-review/config.local.json ~/config.local.prototype.json
```

The product does not touch the data of the prototype in `auto-review/data/`. The way back:

1. Stop the containers. Their data stays in the volumes.

   ```
   docker compose -f deploy/compose.yaml down
   ```

2. Turn the webhook of the GitHub App off.
3. Check out the last commit of the prototype, and give it its settings:

   ```
   git checkout c20cfb9
   mv auto-review/config.local.json ~/config.local.product.json
   mv ~/config.local.prototype.json auto-review/config.local.json
   ```

4. Start its units: `pr-review-bot.timer`, which starts `pr-review-bot.service`, and `pr-review-dashboard.service`.

   ```
   systemctl --user enable --now pr-review-bot.timer pr-review-dashboard.service
   ```

The prototype does not know what the product reviewed in the meantime, so it reviews those open pull requests once more.
