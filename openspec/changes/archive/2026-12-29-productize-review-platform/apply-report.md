# Apply Report

## Manual checks

### installation :: Request from another machine
Reason: cannot be automated: the check needs a second machine and the network of the real server
Steps: install the product on the real server as `README.md` says; from a second machine open `http://<address of the server>:<LOCAL_PORT>/health` (8000 when `LOCAL_PORT` is not set); then open `<PUBLIC_URL>/health` through the proxy
Expected: the direct connection is refused; the request through the proxy gets the answer 200

### installation :: Start of the server machine
Reason: cannot be automated: the check restarts the real server machine
Steps: restart the server machine with the installed product; run no command; after 2 minutes open `<PUBLIC_URL>/health`
Expected: the answer is 200 with `ok` for the database, the queue and the worker

## Not verified automatically

### installation :: First start
Reason: a part of the tests was not run — Docker is not installed on the development machine, so the image was never built and the containers were never started. The test with real processes of the API, the worker and the scheduler passes. The containers must be tested once before the first installation.
Steps: on a machine with Docker run `uv run pytest apps/api/tests/test_installation.py -rs`
Expected: 15 tests pass and no test is skipped
Consent: "Да, согласен, архивируй с открытым тестом контейнеров" (developer, 2026-12-29)

## Weakened tests

None.

## Subagent runs

- 1. Monorepo and server settings — 1.1–1.5 — opus — tests pass
- 2. Database — 2.1–2.3 — opus — tests pass
- 3. Connection of the reviewer — 3.1–3.4 — opus — tests pass
- 5. Queue — 5.1–5.3 — opus — tests pass
- 4. Accounts and sign-in — 4.1–4.3 — opus — tests pass
- 6. Review worker — 6.1–6.4 — opus — tests pass
- fix: repeated review in `bridge.py` — — opus — tests pass
- 7. GitHub events and timer — 7.1–7.4 — opus — tests pass
- 9. Actions on the queue — 9.1–9.3 — opus — tests pass
- 8. Settings of repositories — 8.1–8.3 — opus — tests pass
- 10. Records — 10.1–10.3 — opus — tests pass
- 11. Statistics — 11.1–11.2 — opus — tests pass
- 12. Installation — 12.1–12.4 — opus — tests pass, the test of the containers is skipped
- fix: findings of the test review — — opus — tests pass
- own tests — — opus — 1 error: the worker did not stop at the end of a test in `test_worker.py`; the other 23 files pass
- fix: the worker did not always stop — — opus — tests pass
- own tests (`test_worker.py` and the files of the changed code) — — opus — every test passes, the test of the containers is skipped

## Notes for the review

Additions to the design:

- `bridge.py settings` is a sixth command. The scenario "Source of a value" needs it.
- `bridge.py run` also reports each commit status. The server needs it to end a `pending` status.

Decisions that no artifact describes:

- A suspended App counts as removed. A repository that a team lead turned off stays off after a new installation.
- A review with `dry_run` ends as `done` with the note "Dry run: nothing was sent to GitHub".
- The worker stops a run after 2 hours.
- Refused events give at most one log entry for each reason in 10 minutes.
- A request gets 502 when GitHub or the server settings do not answer.
- Findings that were not confirmed count in the lists and in the statistics.
- When the database does not answer, the health check also shows the worker as `failed`.

Changes of the old behaviour of the reviewer, outside the review itself:

- A second review of the same commit can now be published. Before, the first review could be taken as its result.
- A repository with an earlier data folder also gets a "found" time. So its old pull requests are left alone.

Known limits:

- No route gives the login of the current session. The later frontend needs one after a reload of the page.
- Statistics do not read `skip_repos`. Old open pull requests of a repository that the server file turned off still count.
- After a change of `skip_repos` and a restart, a waiting review can start before the first run of the timer ends it.
- When GitHub gives no answer for 10 minutes after the last attempt, the review ends as `failed`, and the commit can keep the status `pending`.
- A query that PostgreSQL blocks for a long time can delay the stop of the worker. Docker then ends it after 30 seconds. Known from reading only.
- The project has no lint, type or build command, so no quality check was run.
