# Tasks

## 1. Monorepo and server settings

Depends on: none
Area: pyproject.toml, uv.lock, .gitignore, openspec/test-commands.md, apps/
Shared: dependencies, settings, database

- [x] 1.1 Create the uv workspace (`pyproject.toml` with the pytest settings for `tests/` and `apps/api/tests/`), the
  package `apps/api/platform_api` and `apps/web/README.md`. Verify that `uv run pytest tests/test_review_status.py`
  passes with the existing tests.
- [x] 1.2 Add the test fixtures of `apps/api/tests/conftest.py`: embedded PostgreSQL and Redis, one database for each
  run, a steered clock. Verify with a test that writes and reads one row and one Redis key.
- [x] 1.3 Write failing tests for `installation`: "Missing required setting", "Key file cannot be read";
  `review-records`: "Token in an error", and verify they fail.
- [x] 1.4 Implement the required settings, the check at the start and the masking of secrets for errors and log
  entries. Verify that the tests of 1.3 pass.
- [x] 1.5 Update `openspec/test-commands.md` to `uv run pytest <file>` and `uv run pytest`, and
  `openspec/project-tools` with `uv`. Verify the first command with one
  test file and the second one with `uv run pytest --collect-only`.

## 2. Database

Depends on: 1
Area: apps/api/platform_api/db/, apps/api/tests/test_database.py
Shared: migrations, database

- [x] 2.1 Write failing tests for `installation`: "Update", "Change of the database fails", and verify they fail.
- [x] 2.2 Create the models and the first migration: accounts, sessions, sign-in failures, repositories, common and
  repository settings, pull requests, reviews, attempts, steps, findings, log, GitHub events, worker heartbeat; with
  the partial unique indexes of design decision 3. Verify that the migration and the models give the same structure.
- [x] 2.3 Run the migrations in one transaction before the API listens, and let the worker and the scheduler wait for
  the current version. Verify that the tests of 2.1 pass.

## 3. Connection of the reviewer

Depends on: 1
Area: auto-review/, tests/, dashboard/, deploy/
Shared: database

- [x] 3.1 Write failing tests for `pull-request-selection`: "Attempts are left", "No attempts are left", "New commit
  after three failures", "Repeat after three failures"; `repository-settings`: "File against the common places",
  "Dashboard against the server settings", "Team lead against the file", "Server settings for one repository";
  `review-status`: "First attempt fails", "Third attempt fails", "Failure after a request" with `tests/support.py`,
  and for the five commands of `bridge.py` (events, result, error, `go` and `stop` before the publishing). Verify they
  fail.
- [x] 3.2 Change the edges of `auto-review/prbot.py` as design decision 2 says: listener for steps, log and results,
  settings of the team leads from a JSON file at the two places of the order, selection for one pull request. Verify
  that the existing tests in `tests/` pass with unchanged assertions.
- [x] 3.3 Remove the SQLite code, `slot`, `cycle` and `report` from `prbot.py`, together with their only users:
  `dashboard/` and the systemd units in `deploy/`. Change `configure(dashboard=...)` in `tests/support.py` to the JSON
  file. Verify that the tests in `tests/` pass and that no file outside `README.md` and `openspec/` names the removed
  parts.
- [x] 3.4 Implement `auto-review/bridge.py`. Verify that the tests of 3.1 pass, also with stub programs `gh` and
  `claude` in a real process.

## 4. Accounts and sign-in

Depends on: 2
Area: apps/api/platform_api/access/, apps/api/platform_api/app.py, apps/api/platform_api/__main__.py, apps/api/tests/test_access.py, apps/api/tests/test_accounts.py
Shared: assembly, database

- [x] 4.1 Write failing tests for `user-access`: "Correct password", "Letter case of the login", "Wrong password",
  "Unknown login", "Blocked account", "Eleventh try", "After the pause", "Login that does not exist", "Sign-out",
  "Unused session", "Used session", "First account", "Login exists already", "Short password in the command", "No
  account yet", "Existing login", "Wrong login", "Short password", "Block an account", "Block the own account", "New
  password for an account", "Short password in a reset", "Reset of the own password", "Unblock an account", "Unknown
  account", "List of accounts", "Correct present password", "Wrong present password", "New password is too short", and
  verify they fail.
- [x] 4.2 Implement the sign-in, the sessions, the limit of wrong passwords, the sign-in check for every route (a test
  walks through all routes of the server) and the check of `Origin`. Verify that the sign-in and session tests pass.
- [x] 4.3 Implement the management of accounts, the change of the own password and the command `create-user`. Verify
  that all tests of 4.1 pass.

## 5. Queue

Depends on: 2
Area: apps/api/platform_api/queue/, apps/api/tests/test_queue.py
Shared: database

- [x] 5.1 Write failing tests for `review-queue`: "Commit during the review", "Commit between two attempts", "Attempt
  fails after a new commit", "Order of arrival", "Several pull requests from one run of the timer", "Requested review
  goes first", "Two requests", "Request ends a pause", "Quiet time does not hold others", "All places are taken", "Two
  pull requests of one repository", "Limit is raised", and verify they fail.
- [x] 5.2 Implement the changes of the queue: put in, replace by a newer commit, request, cancel, repeat, finish, and
  the end of the waiting reviews of a repository that is off or removed. Verify with the tests of "A pull request is
  in the queue once", also with two parallel connections.
- [x] 5.3 Implement `dispatch` with the order, `not_before`, `max_parallel` and one review for each repository. Verify
  that all tests of 5.1 pass.

## 6. Review worker

Depends on: 3, 5
Area: apps/api/platform_api/worker/, apps/api/tests/test_worker.py, apps/api/tests/test_restart.py
Shared: database

- [x] 6.1 Write failing tests for `installation`: "Model refuses the token"; `review-queue`: "Successful review",
  "Attempt fails and attempts are left", "Last attempt fails", "Nothing to review again", "Requested review after a
  merge of the base branch", "Pull request became a draft", "Requested pull request was closed", "Requested review
  keeps running", "Cancel between two attempts", "Repository turned off between two attempts", "Commit has a final
  status", "Restart with waiting reviews", "Restart during a review", "Restart during the last attempt", "Restart
  right after publishing", and verify they fail.
- [x] 6.2 Implement the taskiq broker, `run_review` with the process of `bridge.py`, and the saving of steps,
  attempts, findings and results. Verify with the tests of "Every review has one state" and "The rules are checked
  again at the start".
- [x] 6.3 Implement the stop of a running review, the `go` before the publishing and the status `error` of a cancelled
  review. Verify with the tests of "A cancelled review leaves no pending status".
- [x] 6.4 Implement the heartbeats, the loop of 5 seconds and the recovery after a restart. Verify that all tests of
  6.1 pass.

## 7. GitHub events and timer

Depends on: 6
Area: apps/api/platform_api/triggers/, apps/api/platform_api/app.py, apps/api/tests/test_events.py, apps/api/tests/test_sweep.py
Shared: assembly, database

- [x] 7.1 Write failing tests for `installation`: "Event while the database is off"; `pull-request-selection`: "Last
  commit was cancelled", "New commit after the cancelling", "Reopened pull request"; `review-triggers`: "Correct
  signature", "Wrong signature", "No signature", "Event of another kind", "Opened pull request", "Skipped pull request
  in an event", "Draft marked as ready in an event", "New commit in an event", "Second commit in the quiet time",
  "Repeated delivery", "Repository is off", "Closed while waiting", "Closed while running", "App installed on a
  repository", "Pull request older than the installation", "App removed from a repository", "App removed during a
  review", "Missed event", "Pull request is already in the queue", "Missed closing", "One repository cannot be read",
  "Cancelled review is left alone", and verify they fail.
- [x] 7.2 Implement `POST /webhooks/github`: signature, saving, answer. Verify with the tests of "Only genuine GitHub
  events are accepted" and "An event is not lost in silence".
- [x] 7.3 Implement the handling of the events of pull requests and installations. Verify with the event tests.
- [x] 7.4 Implement `sweep` and its schedule, the start of `sweep` with the worker, and the daily removal of handled
  events. Verify that all tests of 7.1 pass.

## 8. Settings of repositories

Depends on: 4, 6, 7
Area: apps/api/platform_api/settings_api/, apps/api/platform_api/app.py, apps/api/tests/test_settings_api.py
Shared: assembly, database

- [x] 8.1 Write failing tests for `repository-settings`: "Turn a repository off", "Turn a repository on", "Turn an
  unknown repository off", "Pull request opened while the repository was off", "Repository in the skip list of the
  server", "List with a repository that is off", "No repositories", "Set a rule", "Remove a rule", "Value outside the
  limits", "Rules of an unknown repository", "Wrong expression", "Source of a value", "Common setting", "Common number
  outside the limits", "Wrong model or effort", "Wrong type of a common setting", "Unknown setting", "Remove a common
  value", "Change of an approval setting", "Read the approval settings"; `user-access`: "Request from another site",
  "Create an account", and verify they fail.
- [x] 8.2 Implement the list of repositories and the switch on and off. Verify with the tests of "A team lead turns a
  repository on or off" and "The repositories are listed".
- [x] 8.3 Implement the common settings and the rules of one repository with their checks, the source of each value
  and the file for the reviewer. Verify that all tests of 8.1 pass.

## 9. Actions on the queue

Depends on: 4, 6
Area: apps/api/platform_api/queue_api/, apps/api/platform_api/app.py, apps/api/tests/test_queue_api.py
Shared: assembly, database

- [x] 9.1 Write failing tests for `review-queue`: "Queue with entries", "Empty queue", "Requested review of a skipped
  pull request", "Already in the queue", "Review runs already", "Closed pull request", "Unknown pull request",
  "Unknown repository", "Repository is off", "Cancel a waiting review", "Cancel a running review", "Too late to
  cancel", "Cancel a finished review", "Cancel an unknown review", "New commit after a cancelled review", "Repeat a
  failed review", "Repeat a waiting review", "Repeat for a closed pull request", "Repeat an old review", "Repeat an
  unknown review"; `user-access`: "Data without a session", "Action without a session", and verify they fail.
- [x] 9.2 Implement the list of the queue and the request of a review. Verify with the tests of "A team lead sees the
  queue" and "A team lead asks for a review".
- [x] 9.3 Implement the cancel and the repeat, and the log entries with the login. Verify that all tests of 9.1 pass.

## 10. Records

Depends on: 4, 6, 9
Area: apps/api/platform_api/records/, apps/api/platform_api/app.py, apps/api/tests/test_records.py, apps/api/tests/test_log.py
Shared: assembly, database

- [x] 10.1 Write failing tests for `review-records`: "Finished review", "Finding that was not confirmed", "Failed
  review", "Unknown review", "Running review", "Second attempt", "Second page", "Filter by repository", "Nothing
  found", "States of open pull requests", "Draft with a review", "New commit after a review", "Failed review after a
  published one", "Only a failed review", "Only problems", "Second page of the log", "Action of a team lead", "Old
  review", "Removed repository", and verify they fail.
- [x] 10.2 Implement one review in full and the list of reviews. Verify with their tests.
- [x] 10.3 Implement the open pull requests and the log. Verify that all tests of 10.1 pass.

## 11. Statistics

Depends on: 10
Area: apps/api/platform_api/statistics/, apps/api/platform_api/app.py, apps/api/tests/test_statistics.py
Shared: assembly, database

- [x] 11.1 Write failing tests for `review-records`: "Totals", "Times", "Border of the period", "Review that was not
  published", "Groups", "No data", "Wrong period", and verify they fail.
- [x] 11.2 Implement the statistics as queries of the database. Verify that all tests of 11.1 pass.

## 12. Installation

Depends on: 7, 8, 9, 11
Area: deploy/, README.md, apps/api/platform_api/health.py, apps/api/platform_api/app.py, apps/api/tests/test_installation.py, apps/api/tests/test_health.py
Shared: assembly, settings, docker, database

- [x] 12.1 Write failing tests for `installation`: "First start", "Start of the server machine", "Request from another
  machine", "Request through the proxy", "Everything works", "Worker does not run", "Database does not answer", and
  verify they fail. The test of the containers is skipped only when Docker is missing.
- [x] 12.2 Implement `GET /health`. Verify with the health tests.
- [x] 12.3 Create `deploy/Dockerfile`, `deploy/compose.yaml` and `deploy/.env.example`. Verify that all tests of 12.1
  pass.
- [x] 12.4 Rewrite `README.md`: installation, proxy, GitHub App, first account, update, backup of the database, the
  most important calls of the API, way back to the prototype. Verify that every command and every path in it exists,
  and that only the way back names the removed parts.

## 13. Final checks

Depends on: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12
Area: openspec/changes/productize-review-platform/, apps/api/, auto-review/, tests/
Shared: database, docker

- [x] 13.1 Run the `test-reviewer` subagent and fix its blocker and major findings. Verify that
  `reviews/test-review.md` has no open one.
- [x] 13.2 Run the change's own test files with `uv run pytest <files>` and fix what fails. Verify that all pass.
- [x] 13.3 Write `apply-report.md` as `openspec/protocols/apply.md` section 7 says, with the manual checks and, when
  Docker was missing, the skipped test of the containers. Verify with
  `node openspec/tooling/checks/check-apply-report.mjs --change productize-review-platform`.
- [x] 13.4 Verify that
  `node openspec/tooling/checks/check-traceability.mjs --change productize-review-platform --markers` reports no error.
