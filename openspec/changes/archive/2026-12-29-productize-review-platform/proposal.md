# Proposal

## Why

The review itself works well, but everything around it is a prototype: a timer, a one-file web page and a shared
password. The bot is going to review all projects of the company, so its surroundings must become a full product.
[desc][Q2]

## What Changes

- A GitHub event about a new pull request or a new commit puts the pull request into the queue at once. A timer finds
  what the events missed. [Q5][Q6]
- A review queue shows what waits, what runs and what failed. A team lead can cancel a review and repeat it.
  [Q7]
- The server gives the full record of one review: all findings, the progress and the errors. [Q7]
- A team lead turns a repository on or off and changes its rules through the server. [Q7]
- Team leads sign in with a personal login and password. Everyone who can sign in can do everything; there are no
  other roles. [Q3][Q13]
- The rules of automatic approval stay in a file on the server and cannot be changed through the server's interface.
  [Q8]
- The product is installed as a set of Docker containers that one command starts. [Q9]
- The repository becomes a monorepo with a place for the frontend. The server offers all data and actions that the
  future sections need. The frontend application itself is not part of this change. [Q1][Q14]
- **BREAKING**: the present statistics page and its shared password are removed. There is no page until the new
  interface is built. [Q15]
- **BREAKING**: the product starts with empty data. The history, the statistics and the state of the prototype are not
  moved. [Q10]

### Out of scope

- Changes of the review itself: its rules, the requests to the model and the look of the review on GitHub. [Q11]
- GitLab and Bitbucket. [Q11]
- Payment, price plans and limits per client. [Q11]
- The new user interface, which follows after the design. [Q1][Q11]
- End-to-end tests in a browser, which come with the new interface. [Q16]

## Capabilities

### New Capabilities

- `review-triggers`: how GitHub events and the timer bring pull requests into the queue. [Q5][Q6]
- `review-queue`: the order, the states, the cancelling and the repeating of reviews. [Q7]
- `review-records`: the data about reviews that the server offers: one review in full, statistics, open pull requests
  and the log. [Q7][Q14]
- `user-access`: the accounts of team leads, the sign-in and the protection of every action. [Q3][Q13]
- `installation`: the start, the update and the health of the product as a set of containers. [Q9]

### Modified Capabilities

- `pull-request-selection`: a review that a team lead cancelled is not selected again by itself, and a repeated review
  gets a fresh count of attempts. [Q7]
- `review-status`: a request of a team lead starts the count of attempts again before the status `error`. [Q7]
- `repository-settings`: a team lead turns a repository on or off and sets its rules through the server; the order of
  the settings gets this new place. [Q7][Q8]

## Impact

- `dashboard/` and `deploy/` (the systemd units) are removed; containers replace them. [Q9][Q15]
- `auto-review/` keeps the review logic. Only its connection to the queue, the settings and the storage changes.
  [desc][Q11]
- GitHub App: it needs a webhook address and a webhook secret, and the server needs an address that GitHub can reach.
  [Q5]
- The existing tests of the reviewer stay valid, because the behaviour of the review does not change. [Q11]
- New dependencies: FastAPI for the server, PostgreSQL for the data, Redis with taskiq for the queue. [Q17][Q18][Q19]
- The proxy of the server gives HTTPS; the product listens only on a local port. [Q20]
- Reviews, findings and the log are kept without a time limit. [Q22]

## Assumptions & Open Questions

- Pull requests that were open before the first start are left alone, as the existing rule for a newly found repository
  says. A team lead can ask for a review of such a pull request. [assumption]
- Every repository on which the GitHub App is installed is on by default, as today. [assumption]
- A cancelled review is not started again by the timer. A new commit or a team lead's request starts it again.
  [assumption]
- The commit status of a cancelled review becomes `error` with the text "The review was cancelled", because GitHub
  cannot delete a status and `pending` would stay for ever. [assumption]
- The first account is created with a command on the server. After that, any team lead creates, blocks and resets
  accounts. [assumption]
- The settings of one repository that a team lead can change are the 12 settings that `.pr-review.json` accepts, plus
  on and off. The model and the effort stay common to all repositories. [assumption]
- A review that a restart of the server interrupts goes back into the queue. [assumption]
- The timer looks for missed pull requests every 15 minutes. A failed attempt is repeated after 5 minutes. [assumption]
- The bot reviews one pull request of a repository at a time, as today, because the reviews of a repository share one
  copy of its code. [assumption]
- A review that a team lead asks for goes to the front of the queue. [assumption]
- Turning a repository off removes its waiting reviews; a running review finishes. [assumption]
- The common settings that a team lead can change are `max_parallel`, `quiet_minutes`, `max_findings`,
  `min_confidence`, `language`, `model`, `effort` and `skip_titles`. [assumption]
- The server file for one repository stays stronger than the team lead's value for it. [assumption]
- A password has at least 12 characters. A sign-in ends after 7 days without use. Ten wrong passwords for one login
  within 15 minutes block its sign-in for 15 minutes. [assumption]
- The selection rules are checked again when a waiting review starts. A team lead's request also ends a pause.
  [assumption]
- The open pull requests take their state from the last published review, also when newer commits exist, as today.
  [assumption]
- Statistics use calendar days in UTC. A page holds 50 reviews or 100 log entries. [assumption]
- The queue shows failed reviews of the last 7 days. A running review stops within 30 seconds after a cancel. The
  worker counts as failed after 2 minutes without a sign of life. [assumption]
- A run that a restart interrupts counts as one attempt, so that a review that stops the server cannot repeat for ever.
  [assumption]
- A new commit replaces a review that waits for its next attempt. The earlier review ends as cancelled. [assumption]
