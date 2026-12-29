# Tasks

## 1. Project of the interface and its files on the server

Depends on: none
Area: apps/web/ (project files), apps/api/platform_api/app.py, apps/api/platform_api/access/control.py, apps/api/platform_api/settings.py, deploy/, .dockerignore, .gitignore, README.md, openspec/project-tools, openspec/test-commands.md
Shared: dependencies, settings, assembly, database

- [x] 1.1 Create the Vite project in `apps/web/` with React, TypeScript, Vitest (also its browser mode), Testing
  Library, MSW, the linter and the scripts `test`, `check` and `build`. Verify with one test of an empty page that
  `npm --prefix apps/web test -- src/app/App.test.tsx` passes, and that `npm --prefix apps/web run check` passes.
- [x] 1.2 Write failing tests in `apps/api/tests/test_web_files.py` for `user-access`: "Interface without a session",
  "Unknown address of the API". Verify that they fail.
- [x] 1.3 Serve the built files and `index.html` as design decision 2 says, with the check of the path in
  `AccessControl` and the headers. Verify that the tests of 1.2 and `apps/api/tests/test_access.py` pass, also for
  encoded paths such as `/api%2Fv1/queue`.
- [x] 1.4 Add the build stage to `deploy/Dockerfile` and the sources to `.dockerignore`. Verify with
  `apps/api/tests/test_installation.py` that the stage and the copied folder are there, and on a machine with Docker
  that the image builds.
- [x] 1.5 Describe the build, the tests and the development server of the interface in `README.md` and
  `apps/web/README.md`, and add `node` and `npm` to `openspec/project-tools` and the second test command as a note to
  `openspec/test-commands.md`. Verify each written command by running it.

## 2. Database

Depends on: none
Area: apps/api/platform_api/db/, apps/api/tests/test_database.py
Shared: migrations, database

- [x] 2.1 Write a failing test that updates a database of the present version with a review, an attempt and a pull
  request, and expects empty new columns and the two new tables. Verify that it fails.
- [x] 2.2 Add the columns and tables of design decision 4 to the models and in one migration. Verify that the test of
  2.1 passes and that the migration and the models give the same structure.

## 3. Tokens and limits from the reviewer

Depends on: none
Area: auto-review/prbot.py, auto-review/bridge.py, tests/
Shared: none

- [x] 3.1 Let the stub of the model in `tests/support.py` answer in the form `stream-json`, with a recorded
  `rate_limit_event`, `modelUsage` and a refusal. Verify that the existing tests fail only because the reviewer still
  reads the old form.
- [x] 3.2 Write failing tests in `tests/test_bridge.py`: the messages `tokens` (cache included) and `limits` (rounded
  down), a run without limits, the error code `limit` for each of the three signs of design decision 5, a refusal at
  the third attempt without the status `error`, and the command `limits`. Verify that they fail.
- [x] 3.3 Read the stream in `ask_claude`, and add the messages, the error code and the command to `bridge.py` and its
  docstring. Verify that the tests of 3.2 and the existing files `tests/test_review_status.py` and
  `tests/test_repeat_review.py` pass.

## 4. Signals of the reviewer

Depends on: 3
Area: auto-review/bridge.py, auto-review/config.json, tests/
Shared: none

- [x] 4.1 Add reactions with their owners, comments and their deletion to the stub of GitHub in `tests/support.py`.
  Verify with a small test of the stub.
- [x] 4.2 Write failing tests in `tests/test_signals.py` for `review-signals`: "Signals in a dry run", "Reactions
  switched off". Verify that they fail. Add tests for: a second equal call changes nothing, a comment without a saved
  number is found, a deleted comment is no problem, and a reaction of a person stays.
- [x] 4.3 Implement `bridge.py signals`, the state `pending` in `bridge.py status`, and no own reaction in a run of
  the bridge, as design decision 7 says. Verify that the tests of 4.2 and `tests/test_bridge.py` pass.

## 5. The queue waits for a limit

Depends on: 2, 3
Area: apps/api/platform_api/queue/, apps/api/platform_api/worker/, apps/api/tests/
Shared: database

- [x] 5.1 Let `apps/api/tests/stub_bridge.py` report limits and tokens, end with the error `limit` and answer the
  command `limits`. Write failing tests in `apps/api/tests/test_limits.py` for `subscription-limits`: "Limits after a
  review", "Review that fails later", "Run without limits", "Two reports in one week", "New week", "Week without a
  review". Verify that they fail.
- [x] 5.2 Save limits, weeks and tokens in the worker, with the rules of design decision 4. Verify that the tests of
  5.1 pass.
- [x] 5.3 Write failing tests in `apps/api/tests/test_limit_wait.py` for `subscription-limits`: "Limit is used up",
  "Queue goes on after the reset", "Both limits are used up", "Refused below 100%", "Running review at the limit",
  "Request during the wait", "Restart during the wait", "Refused because of a limit", "Refused at the third attempt",
  "Cancelled at the limit", "Bigger subscription", "Limit is still used up", "Unknown reset time"; `review-queue`:
  "Limit refusal is not a failed attempt"; `review-tokens`: "Tokens of one attempt", "Tokens of two attempts",
  "Attempt without a report". Verify that they fail.
- [x] 5.4 Hold `dispatch`, put a refused review back, and ask once an hour, as design decision 6 says. Verify that the
  tests of 5.3, `apps/api/tests/test_queue.py`, `apps/api/tests/test_worker.py` and `apps/api/tests/test_restart.py`
  pass.

## 6. Data for the pages

Depends on: 1, 2, 5
Area: apps/api/platform_api/records/, apps/api/platform_api/statistics/, apps/api/platform_api/limits_api/, apps/api/platform_api/worker/, apps/api/platform_api/access/routes.py, apps/api/platform_api/app.py, apps/api/tests/
Shared: assembly, database

- [x] 6.1 Write failing tests in `apps/api/tests/test_status_api.py` and `apps/api/tests/test_limits_api.py` for `GET
  /session`, `GET /status` (worker online, offline after 2 minutes, never started; the latest of two reset times) and
  `GET /limits` (all weeks, no data). Verify that they fail.
- [x] 6.2 Implement the three routes, and let the worker write `max_parallel` into its heartbeat row. Verify that the
  tests of 6.1 and `apps/api/tests/test_health.py` pass.
- [x] 6.3 Write failing tests in `apps/api/tests/test_records.py` and `apps/api/tests/test_statistics.py` for the
  tokens of a review, of the list, of a period and by repository, with unknown numbers. Verify that they fail.
- [x] 6.4 Add the fields for tokens and the route `GET /choices`. Verify that the tests of 6.3 pass, and with one more
  test that `/choices` holds a repository without the App.

## 7. Queue for the pages

Depends on: 5, 6
Area: apps/api/platform_api/queue/changes.py, apps/api/platform_api/queue_api/, apps/api/platform_api/settings_api/routes.py, apps/api/tests/
Shared: database

- [x] 7.1 Write failing tests in `apps/api/tests/test_queue_api.py` for `review-pages`: "Move a review to the front",
  "Move a review that started", "Move an unknown review"; `review-queue`: "Moved review goes before requests". Verify
  that they fail. Add a test in which two team leads move two reviews at the same time.
- [x] 7.2 Implement `move-to-front` and save `requested_by` for every request, as design decision 3 says. Verify that
  the tests of 7.1 and `apps/api/tests/test_queue.py` pass.
- [x] 7.3 Write failing tests for the new fields of `GET /queue` and for `own_rules` of `GET /repositories`, and
  implement both. Verify that they pass together with `apps/api/tests/test_settings_api.py`.

## 8. Signals on GitHub

Depends on: 4, 5, 7
Area: apps/api/platform_api/worker/, apps/api/tests/
Shared: database

- [x] 8.1 Let `apps/api/tests/stub_bridge.py` keep reactions, comments and statuses, and refuse them when a test says
  so. Write failing tests in `apps/api/tests/test_signals.py` for `review-signals`: "Review comes into the queue",
  "Review starts", "Review ends", "Attempt fails and the review waits again", "Waiting review is cancelled", "New
  commit while the review waits", "Reaction of a person". Verify that they fail.
- [x] 8.2 Implement the part `signals` of the worker for the reactions, as design decision 7 says. Verify that the
  tests of 8.1 pass.
- [x] 8.3 Write failing tests in `apps/api/tests/test_late_reviews.py` for `review-signals`: "Comment about the
  delay", "Pull request during the delay", "Comment without a time", "Reset time changes", "Late review starts", "Late
  review is cancelled", "Restart with a comment", "GitHub refuses the reaction", "GitHub refuses to delete the
  comment", "Comment was deleted by a person", "App was removed"; `review-status`: "Review waits for a limit", "Review
  waits for a limit without a time", "Repeated review waits for a limit", "New commit during the delay", "Late review
  is cancelled by a team lead". Verify that they fail.
- [x] 8.4 Implement the comment and the status about the delay. Verify that the tests of 8.3 and
  `apps/api/tests/test_worker.py` pass.

## 9. Frame of the interface

Depends on: 1, 6, 7
Area: apps/web/src/app/, apps/web/src/api/, apps/web/src/ui/, apps/web/src/pages/sign-in/, apps/api/tests/test_api_types.py
Shared: assembly

- [x] 9.1 Generate the types of the API into `src/api/`, and add a test in `apps/api/tests/test_api_types.py` that
  fails when the file is out of date. Verify that it passes, and fails after a changed field.
- [x] 9.2 Write failing tests in `src/ui/` and `src/api/` for `web-app`: "Days of a time", "Times with seconds", "Time
  ago", "Time of a reset", "Device in another time zone", "Section loads", "Data does not load", "Error text of the
  server", "Try again", "Refresh fails", "Action is refused", "Action without an answer", "Two presses", "Confirmation
  is refused"; `review-tokens`: "Form of the numbers". Verify that they fail.
- [x] 9.3 Build `src/ui/` and the client: formats, states of a section, dialogs, tables, pager, filters in the
  address, with the colours and fonts of [the design system](sources/D1.md). Verify that the tests of 9.2 pass.
- [x] 9.4 Write failing tests in `src/app/` and `src/pages/sign-in/` for `web-app`: "Sign-in on the page", "Wrong
  password on the page", "Too many attempts on the page", "Empty password", "Link without a session", "Session ends
  during the work", "Open page keeps the session", "Sign-out on the page", "Open a section", "Reload of a page",
  "Unknown address", "Reviews wait", "No review waits", "Worker is online", "Worker is offline", "Worker never
  started", "First visit", "Change of the theme", "Theme after a reload", "Navigation on a phone". Verify that they
  fail.
- [x] 9.5 Build the page `sign-in` per [01-sign-in](sources/ui/01-sign-in.png) and the frame of all pages: navigation,
  header, themes, phone menu, and the addresses of all pages with an empty page for each section. Verify that the
  tests of 9.4 pass.

## 10. Queue page

Depends on: 9
Area: apps/web/src/pages/queue/
Shared: none

- [x] 10.1 Write failing tests in `src/pages/queue/` for `review-pages`: "Running review in the queue", "Places in
  use", "Queue changes by itself", "Open a review from the queue", "Reasons to wait", "Two reasons to wait", "Failed
  attempt of a waiting review", "Requested review in the queue", "Empty queue on the page", "Open a failed review",
  "Repeat from the queue"; `subscription-limits`: "Notice on the queue", "Notice without a name and a time";
  `web-app`: "Table on a phone". Verify that they fail.
- [x] 10.2 Build the `queue` per [03-queue](sources/ui/03-queue.png),
  [03-queue-mobile](sources/ui/03-queue-mobile.png), [21-queue-loading](sources/ui/21-queue-loading.png),
  [22-queue-empty](sources/ui/22-queue-empty.png), [23-queue-limit](sources/ui/23-queue-limit.png) page. Verify that
  the tests of 10.1 pass.
- [x] 10.3 Write failing tests in `src/pages/queue/` for `review-pages`: "Request in the dialog", "Refused request in
  the dialog", "Pull request does not exist", "Number is missing", "Close the request dialog", "Cancel a waiting
  review on the page", "Cancel a running review on the page". Verify that they fail. Add a test for "Move to front" on
  the page.
- [x] 10.4 Build the `request-review-dialog` per [04-request-review](sources/ui/04-request-review.png) and the
  question before a cancel per [24-queue-cancel](sources/ui/24-queue-cancel.png). Verify that the tests of 10.3 pass.

## 11. Reviews and pull requests

Depends on: 9
Area: apps/web/src/pages/reviews/, apps/web/src/pages/pull-requests/
Shared: none

- [x] 11.1 Write failing tests in `src/pages/reviews/` for `review-pages`: "Filter the reviews", "Period with one
  day", "Filtered list is opened again", "Choices of the filters", "Next page of reviews", "Wrong period of reviews",
  "No review matches", "Clear the filters of reviews", "Review that is done", "Finding that is not confirmed", "Review
  that failed", "Review that was cancelled", "Review with a note", "Repeat from the page of a review", "Review that is
  not finished", "Review does not exist"; `review-tokens`: "Unknown tokens". Verify that they fail.
- [x] 11.2 Build the list `reviews` per [05-reviews](sources/ui/05-reviews.png),
  [25-reviews-empty](sources/ui/25-reviews-empty.png). Verify that its tests of 11.1 pass.
- [x] 11.3 Build the page `review-details` per [06-review-done](sources/ui/06-review-done.png),
  [07-review-failed](sources/ui/07-review-failed.png), [26-review-loading](sources/ui/26-review-loading.png). Verify
  that the tests of 11.1 pass.
- [x] 11.4 Write failing tests in `src/pages/pull-requests/` for `review-pages`: "States on the page", "New commit
  since the review", "Links of a pull request", "Pull request without a published review", "Request from the list",
  "Pull request is in the queue already", "No open pull request". Verify that they fail.
- [x] 11.5 Build the page `pull-requests` per [08-pull-requests](sources/ui/08-pull-requests.png),
  [27-pulls-empty](sources/ui/27-pulls-empty.png). Verify that the tests of 11.4 pass.

## 12. Overview and subscription

Depends on: 9
Area: apps/web/src/pages/overview/, apps/web/src/pages/subscription/
Shared: none

- [x] 12.1 Write failing tests in `src/pages/overview/` for `review-pages`: "Numbers of the period", "Another period",
  "One repository", "Weekly limit on the overview", "Weekly limit is unknown", "Weekly limit after the reset",
  "Overview without reviews"; `review-tokens`: "Tokens of a period". Verify that they fail.
- [x] 12.2 Build the page `overview` per [02-overview](sources/ui/02-overview.png),
  [02-overview-mobile](sources/ui/02-overview-mobile.png), [02-overview-light](sources/ui/02-overview-light.png),
  [18-overview-loading](sources/ui/18-overview-loading.png), [19-overview-empty](sources/ui/19-overview-empty.png),
  [20-overview-error](sources/ui/20-overview-error.png). Verify that the tests of 12.1 pass.
- [x] 12.3 Write failing tests in `src/pages/subscription/` for `subscription-limits`: "Present limits", "Reset time
  has passed", "No limit data", "Limit is used up before the first report", "Weekly reset has passed", "Bars of the
  weeks", "More than 8 weeks", "Week with a used-up limit", "Notice on the subscription page", "Notice for both
  limits", "Notice without waiting reviews", "Notice after the reset"; `review-tokens`: "Tokens by repository", "Only
  unknown tokens", "Average with unknown tokens". Verify that they fail.
- [x] 12.4 Build the page `subscription` per [11-subscription](sources/ui/11-subscription.png),
  [30-subscription-empty](sources/ui/30-subscription-empty.png),
  [31-subscription-limit](sources/ui/31-subscription-limit.png). Verify that the tests of 12.3 pass.

## 13. Repositories and settings

Depends on: 9
Area: apps/web/src/pages/repositories/, apps/web/src/pages/settings/, apps/web/src/ui/settings-form/
Shared: none

- [x] 13.1 Write failing tests in `src/pages/repositories/` for `management-pages`: "Turn a repository on", "Turn a
  repository off on the page", "Number of waiting reviews in the question", "Repository is off by the server file",
  "Own rules of a repository", "Open the rules", "No repository yet". Verify that they fail.
- [x] 13.2 Build the page `repositories` per [09-repositories](sources/ui/09-repositories.png),
  [28-repositories-empty](sources/ui/28-repositories-empty.png),
  [29-repositories-off](sources/ui/29-repositories-off.png). Verify that the tests of 13.1 pass.
- [x] 13.3 Write failing tests in `src/pages/repositories/` and `src/pages/settings/` for `management-pages`: "Save
  rules", "Remove an own rule", "Names of the places", "Own rule is not in use", "Wrong rule", "Empty number or
  language", "Wrong expression on the page", "List in a rule", "Nothing was changed", "Rules of a repository that does
  not exist", "Save a common setting", "Save the text settings", "Choose the effort", "Remove a common setting",
  "Wrong common setting", "Wrong model on the page", "Approval on the page". Verify that they fail.
- [x] 13.4 Build the form of the settings and the page `repository-rules` per
  [10-repository-rules](sources/ui/10-repository-rules.png). Verify that its tests of 13.3 pass.
- [x] 13.5 Build the page `settings` per [13-settings](sources/ui/13-settings.png). Verify that the tests of 13.3
  pass.

## 14. Log and accounts

Depends on: 9
Area: apps/web/src/pages/log/, apps/web/src/pages/accounts/, apps/web/src/app/
Shared: none

- [x] 14.1 Write failing tests in `src/pages/log/` for `management-pages`: "Filter the log", "Problem in the log",
  "Next page of the log", "Wrong period of the log", "No entry matches". Verify that they fail.
- [x] 14.2 Build the page `log` per [12-log](sources/ui/12-log.png), [32-log-empty](sources/ui/32-log-empty.png).
  Verify that the tests of 14.1 pass.
- [x] 14.3 Write failing tests in `src/pages/accounts/` for `management-pages`: "Create an account on the page", "Own
  account in the list", "Wrong login on the page", "Login is taken", "Short password on the page", "Block an account
  on the page", "Unblock an account on the page", "New password on the page", "Close a dialog of the accounts",
  "Change the own password", "Present password is wrong". Verify that they fail.
- [x] 14.4 Build the page `accounts` per [14-accounts](sources/ui/14-accounts.png),
  [33-accounts-block](sources/ui/33-accounts-block.png) with the dialogs `new-account-dialog` per
  [15-new-account](sources/ui/15-new-account.png) and `new-password-dialog` per
  [16-new-password](sources/ui/16-new-password.png). Verify that their tests of 14.3 pass.
- [x] 14.5 Build the `change-password-dialog` per [17-change-password](sources/ui/17-change-password.png) and open it
  from the header and from the accounts. Verify that the tests of 14.3 pass.

## 15. Final checks

Depends on: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14
Area: unknown
Shared: database

- [x] 15.1 Run the `test-reviewer` subagent and fix its blocker and major findings. Verify that
  `reviews/test-review.md` says READY or that each finding is fixed.
- [x] 15.2 Test every page in Chromium at a width of 390 pixels for a horizontal scroll, in both themes, with the
  built files. Verify that the test file `src/app/phone.browser.test.tsx` passes.
- [x] 15.3 Run the change's own test files, each with its one-file command, and `npm --prefix apps/web run check`, and
  fix what fails. Verify that all pass.
- [x] 15.4 Write `apply-report.md` as `openspec/protocols/apply.md` section 7 says, with the four manual checks of the
  plan. Verify it with `node openspec/tooling/checks/check-apply-report.mjs --change build-web-interface`.
- [x] 15.5 Verify that `node openspec/tooling/checks/check-traceability.mjs --change build-web-interface --markers`
  reports no error.

## Workflow follow-up

- After the last group comes the E2E stage of `openspec/protocols/e2e.md` with the real server on an empty test database.
  It asks for the permission to install Playwright in its own folder.
- Archive this change after `productize-review-platform`, because two deltas change its specs.
