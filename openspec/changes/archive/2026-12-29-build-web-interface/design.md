# Design

## Context

- The server of `productize-review-platform` is a FastAPI application with PostgreSQL, one review worker and the bridge
  `auto-review/bridge.py` to the reviewer. It has routes for all sections under `/api/v1`, but no page. [Q3]
- `apps/web/` holds only a README. The compose file opens one local port, the one of `api`. [Q20]
- The approved screens show data that the server does not give yet: who asked for a review, why it waits, the places in
  use, the age of the last sign of life, tokens and limits. [Q11][U2][U5][U14]
- The reviewer runs `claude -p` with `--output-format json`, which says nothing about limits. A run with the same flags
  and `--output-format stream-json --verbose` gave the answer, the tokens (`modelUsage`) and a message
  `rate_limit_event` with the used share and the reset time of both windows. This was tested with the sign-in of a
  person and not with a token of `claude setup-token`. The message is not in the documentation. [Q4][Q9]

## Goals / Non-Goals

**Goals:**

- The interface is a set of ready files that the present server gives out. There is no new service. [Q20]
- The server decides, the interface shows. Reasons, places and limits come from the server as data. [Q2]
- What the bot shows on GitHub always follows the state in the database, also after a stop or an error. [Q15][Q18]

**Non-Goals:**

- Rendering on a server, live connections and a mobile application. [Q7][Q20]
- Limits of single models. The interface shows the two windows; a refusal because of another limit still stops the
  queue. [Q9][Q14]

## Decisions

### 1. The interface: React, TypeScript, Vite

- `apps/web/` is a Vite project with React and TypeScript. React Router gives the addresses, TanStack Query loads,
  refreshes and keeps the data. Other ways for the data (own hooks) would rebuild its refresh and error states. [Q20]
- The types of the API come from `/api/v1/openapi.json` with `openapi-typescript`. The generated file is in git, and a
  test of the server fails when it is out of date. [Q2]
- Styles are plain CSS with variables for the two themes, taken from the design system. The bars and charts are HTML and
  CSS, as on the screens; a chart library would only add weight. [D1][Q6][U2][U4]
- The three fonts come as packages into the build. No page asks another site for anything. [D1]
- Folders: `src/api/` (client, types), `src/app/` (router, shell, theme, session), `src/ui/` (buttons, tables, dialogs,
  states, formats of times and numbers), `src/pages/<section>/`. [Q3]
- Tests run with Vitest, Testing Library and MSW, which plays the server. Command: `npm --prefix apps/web test -- <file>`
  with a path relative to `apps/web`. Checks: `npm --prefix apps/web run check` (types, lint, build). [Q8]

### 2. The API server gives out the files

- `api` serves `apps/web/dist`: files under `/assets/` with a cache of one year, and `index.html` without a cache for
  every other GET that is not under `/api/`, `/webhooks/` or `/health`. The folder can be set with `WEB_FILES`. Without
  the folder the server starts and answers these addresses with 404. [Q20]
- `AccessControl` lets GET and HEAD pass without a session when the decoded path is not `/api` and does not begin with
  `/api/` or `/webhooks/`. Every new route of data under `/api/` stays closed by itself. [Q3]
- The answers with files get `Content-Security-Policy: default-src 'self'` with `frame-ancestors 'none'`, because titles
  and findings are texts of other people. The interface shows them only as text and never as HTML. [Q3]
- The image gets one more build stage with Node.js 22 that builds the files. The final image holds only the files. An
  own container with a web server would need a second port or a proxy in the product. [Q20]

### 3. Additions to the API

| Route | Use |
|---|---|
| `GET /session` | the login of the signed-in team lead, for the header [Q3] |
| `GET /status` | time of the server, last sign of life of the worker, numbers of running and waiting reviews, `max_parallel`, the limit that holds the queue [Q11][U5] |
| `GET /queue` | the same list, with new fields: `requested_by`, `not_before`, `started_at`, `steps`, `finished_at` [U5] |
| `POST /reviews/{id}/move-to-front` | "Move to front"; 409 "The review does not wait", 404 for an unknown review [U5] |
| `GET /choices` | all repositories and authors that the product knows, from the database, for the filters [U8] |
| `GET /repositories` | new field `own_rules` [U12] |
| `GET /limits` | both windows, the weeks, the limit that holds the queue [Q9] |
| `GET /reviews`, `GET /reviews/{id}`, `GET /statistics` | new fields for tokens [Q10] |

- `/status` never starts the reviewer. The worker writes the `max_parallel` that it uses into its heartbeat row. [U5]
- A moved review gets `requested_at` one microsecond before the smallest one of the waiting reviews, or the present time
  when there is none, with `requested_by`, and `not_before` becomes empty. So the order of the queue keeps its one rule.
  A column for the place would need a second rule. [Q11]
- The interface asks `/queue` every 5 seconds on the queue page and `/status` every 30 seconds everywhere. A live
  connection saves little for a few team leads. [Q3]

### 4. Data

One migration adds [Q4][Q9][Q10]:

- `reviews.requested_by`; `reviews.late_status`, the text about the delay that the commit has now; `attempts.tokens`
  (empty: unknown); `worker_heartbeat.max_parallel`. [Q10][Q18]
- `pull_requests.reaction` and `pull_requests.late_comment_id`, `pull_requests.late_comment`: what GitHub shows now.
  [Q17][Q18]
- `subscription_limits`: one row for each of `five_hour`, `week` and `other` with `used_percent`, `resets_at`,
  `reported_at`. `other` exists only after a refusal that names neither window. [Q9][Q14]
- `limit_weeks`: `resets_at` and the highest `used_percent` of each week. Nothing deletes rows. [Q9]

The same reset time can differ by seconds between two reports, so times that differ by less than an hour are one window.
A report from a review never lowers the percentage of the same window, because reports of parallel reviews can come in
the wrong order. Only the hourly question can lower it. [Q9]

### 5. Tokens and limits from the reviewer

- `prbot.py` runs `claude` with `stream-json --verbose` and reads the lines at the end: the last `rate_limit_event` and
  the `result`, whose fields are the ones that it reads today. [Q4][Q10]
- `bridge.py` gets the progress messages `tokens` and `limits`, the error code `limit` with the name and the reset time
  of the used-up limit when they are known, and the command `limits`. [Q14]
- A run counts as refused because of a limit when it gave no answer and one of these is true: the last
  `rate_limit_event` has the status `rejected`; the result has `api_error_status` 429; its text says that the usage
  limit was reached. A run that gave an answer is a normal review, whatever the limits say. [Q14]
- The command `limits` asks the model that the settings name one short question without tools. It gives the limits and
  whether the model answered. [Q14]

### 6. The queue waits

- `dispatch` starts nothing while a row of `subscription_limits` has 100% and its reset time is in the future or
  unknown. The rule reads only the database, so it holds after a restart. The end of the wait is the latest of these
  reset times. [Q14]
- For the error code `limit` the worker saves the limit with 100%, ends the attempt with the text "The limit of the
  subscription is used up", takes the attempt off `attempt_count` and sets the review to `waiting` without
  `not_before`. `queued_at` and `requested_at` stay, so the place stays. The number of the attempt goes on, so the
  history stays complete. [Q14]
- `bridge.py run` gets `--attempt` from the count without this attempt. A refusal at the third attempt sets no status
  `error`. [Q14]
- While the queue is held, the worker runs the command `limits` once an hour. An answer of the model replaces the saved
  percentages and removes `other`; when the model answered without a report, the rows with 100% go away. Without this
  question, an owner who buys a bigger subscription would wait for days, and an unknown reset time would hold the queue
  for ever. [Q14]

### 7. Reactions, comment and status follow the state

- A new part of the worker, `signals`, compares on every tick what each pull request should show with what the columns of
  decision 4 say. It calls `bridge.py signals` for the differences, one call at a time for each pull request, and saves
  what GitHub took. After an error it tries again with a growing pause up to one hour, as the statuses of cancelled
  reviews do today. The alternative, a call at every place that changes a state, would lose signals at a stop. [Q15][Q18]
- Wanted: 👀 for `waiting`, 🚀 for `running`, else nothing; the comment and the status about the delay for `waiting` while
  the queue is held. After the reset time the text stays until the review starts. [Q17][Q18][Q19]
- `bridge.py signals <number> [--reaction eyes|rocket] [--comment <text>]` brings the pull request to this state and is
  harmless when it runs twice. It deletes only reactions and comments of the bot. The comment carries a hidden mark, so
  a comment whose number was not saved is found again. A thing that is gone already counts as deleted. [Q17][Q18]
- `dry_run` and the setting `reaction` stay in the reviewer: `signals` obeys them. A run that the bridge starts sets no
  reaction by itself any more. [Q15]
- The status about the delay goes through `bridge.py status` with the state `pending`, and sets `status_pending`. So the
  existing rule for cancelled reviews replaces it with `error`. [Q18]

### 8. How the pages behave

- `src/ui/` has one component for the states of a section: placeholders, error with "Try again", empty text, data. Every
  page uses it. After a failed refresh the data stays with a message. [Q12][U21][U22][U23]
- One client sends all requests. An answer 401 clears all kept data and opens the sign-in page with the wanted address.
  An error without the JSON of the server gets the text about the missing answer. [Q12]
- The dialogs use the element `<dialog>`, which keeps the focus inside and closes with Escape. [Q13][U27]
- The settings pages send `PATCH` with the changed fields only. A number field that is empty or no number goes as `null`,
  so the server gives its own text about the range. "Remove" sends its request at once and keeps the other changed
  fields on the page. [U13][U16]
- The texts of the specs win where a screen has another text or number. [Q11]

## Screens

| Screen | Pages and components |
|---|---|
| sign-in | SignInPage [U1] |
| overview | Shell, OverviewPage, BarChart, SectionState [U2][U3][U4][U21][U22][U23] |
| queue | QueuePage, RunningReview, WaitingTable, FailedTable, LimitNotice, ConfirmDialog [U5][U6][U24][U25][U26][U27] |
| request-review-dialog | RequestReviewDialog in QueuePage [U7] |
| reviews | ReviewsPage, Filters, Pager [U8][U28] |
| review-details | ReviewPage, Findings, Attempts [U9][U10][U29] |
| pull-requests | PullRequestsPage [U11][U30] |
| repositories | RepositoriesPage, ConfirmDialog [U12][U31][U32] |
| repository-rules | RulesPage, SettingsForm [U13] |
| subscription | SubscriptionPage, LimitCard, WeekChart, LimitNotice [U14][U33][U34] |
| log | LogPage, Filters, Pager [U15][U35] |
| settings | SettingsPage, SettingsForm [U16] |
| accounts | AccountsPage, ConfirmDialog [U17][U36] |
| new-account-dialog | NewAccountDialog in AccountsPage [U18] |
| new-password-dialog | NewPasswordDialog in AccountsPage [U19] |
| change-password-dialog | ChangePasswordDialog in Shell [U20] |

## Risks / Trade-offs

- [The token of the server gives no `rate_limit_event`, or a new version of `claude` changes it. [Q4]] → Without the
  message the reviews go on, the subscription page says "No limit data yet", and a refusal still holds the queue. The
  plan has a manual check with the real token. The version of `claude` changes only with the image.
- [The form of a real refusal is not known, because no limit was used up in the test. [Q14]] → Three signs are checked,
  and the text of an unknown refusal is in the attempt. The apply report has a manual check for the first real case. A
  refusal that is not recognised costs attempts, as today.
- [The sum of tokens is not what the subscription counts, because it weighs models and the cache. [Q10]] → The pages name
  the numbers "Tokens" and never derive a share of the limit from them.
- [A comment sends a message to the people of the pull request, and its deletion does not take the message back. [Q18]] →
  There is one comment for a delay; a new time changes it without a new message.
- [An open page prolongs the session of a team lead who left. [Q3]] → "Sign out" and "Block" end it at once. It is in the
  digest for the developer.
- [Many pull requests at the limit mean many calls to GitHub. [Q18]] → At most 5 calls run at one time.

## Migration Plan

1. `productize-review-platform` is done and archived first, because two deltas change its specs. [Q2]
2. The new image brings the files and the migration. The migration only adds columns and tables, so the command of the
   installation stays the same. [Q20]
3. The GitHub App needs no new right: GitHub takes comments and reactions of a pull request with "Pull requests: read
   and write", which the App has. The bot sets its reaction with it today. [Q18]
4. Back: start the earlier image after the migration is taken back. The history of the weeks and the tokens are lost
   then. [Q9]

## Assumptions & Open Questions

- The versions of the packages are the newest stable ones at the time of the first task, with a lock file. [assumption]
- A browser of the last two years is enough. [assumption]
- An attempt that was refused because of a limit stays in the list of attempts with its number, so a review can show more
  than 3 attempts. [assumption]
