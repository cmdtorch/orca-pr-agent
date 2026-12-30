# Design

## Context

- The server gives reviews and the log page by page. It gives pull requests, repositories, accounts, the queue and the
  groups of the statistics as whole lists. This change keeps that split. [desc]
- `Review.pull_request_id` links the reviews of a pull request and has an index, so no migration is needed. [desc]
- The pages share `Table`, `Pager`, `useFilters` and the fields in `apps/web/src/ui/`. The search, the sorting and the
  pages belong there, so that all lists work in the same way. [desc][Q2]

## Goals / Non-Goals

**Goals:**

- One way to search, sort and turn pages for lists of the server and for lists that the browser has in full. [desc][Q2]

**Non-Goals:**

- Pages on the server for the lists that come whole today. [desc]
- Any change of the reviewer in `auto-review/`. [Q3]

## Decisions

### 1. `GET /api/v1/reviews` is replaced

- The answer is `{total, pull_requests: [...]}`. An entry has `review_id`, `repository`, `number`, `title`, `author`,
  `queued_at`, `state`, `verdict`, `risk`, `findings`, `findings_before`, `reviews`, `tokens` and `url`. [Q7]
- A second address beside the old one was refused, because nobody uses the old call outside the interface. [Q7]
- The last review of a pull request is the one with the newest `queued_at`, then the largest `id`: a window function
  over the reviews. The filters by state and period come after this choice, never before it. Otherwise a pull request
  would show an older review that matches. [desc]
- The verdict, the risk and the findings come from the last review. When it has a `note`, they come from the last
  earlier review with a verdict. `findings_before` comes from the review with a verdict before that one. [Q6]

### 2. Search and sorting on the server

- `search` compares with the title and with `#` and the number, and in the log with the text. It ignores the letter case
  and takes `%`, `_` and `\` as plain signs. It has at most 200 characters and refuses the sign NUL as the filters do.
  [desc]
- `sort` is one of a fixed list of names and `direction` is `asc` or `desc`. Another value gets 422. The names lead to
  expressions in the code, so no text of a request comes into the SQL. [desc]
- Empty values come last in both directions, texts are compared in lower case, and the `id` is the last criterion. So no
  entry is on two pages. [desc]

### 3. The history comes with the review

- `GET /api/v1/reviews/{id}` gets `history`, a list with `id`, `number`, `state`, `verdict`, `findings`, `commit` and
  `queued_at`, and `history_tokens`. One request fills the page, and the refresh of a running review refreshes the
  history too. [desc][Q2]
- A call of its own for the history was refused: it would add a second state of loading and error on one page. [desc]
- The link of a history entry passes on the filters of the list, so "Reviews" still leads back to them. [desc][Q2]

### 4. Shared parts of the interface

- A `Column` of `Table` can name its sorting and its first direction. `Table` then draws a button in the title with
  `aria-sort`, and on a phone the field "Sort by" with the button for the direction. [desc][Q2]
- `useFilters` also keeps `search`, `sort` and `direction` in the address. Values that the page does not know count as
  not set. [desc]
- A new hook `useLocalList` searches, sorts and cuts a whole list in the browser. The queue, the overview and the
  subscription use it with a state in the page, because two tables there would share one address. [desc][Q2]
- `Pager` draws nothing for one page. [Q2]
- A new `SearchField` changes the address after 300 ms without a key. So the server does not get a request for each
  letter. [desc]
- Sorting in the browser for the lists of the server was refused: it would sort only the page on the screen. [desc]

### 5. The choice of the model

- A new kind of field, `model`, is a select with the four names and "Other". "Other" shows a text field below it. A value
  outside the four names begins as "Other". [Q3]
- The four names are a list in `fields.ts` next to `EFFORTS`. The server keeps its check of any valid name, so it needs
  no change and accepts an exact version. [Q3]

## Screens

| Screen | Pages and components |
|---|---|
| reviews | ReviewsPage, Table, SearchField, Pager [U1][U12][U13] |
| review-details | ReviewPage, History (new) [U2][U3][U14] |
| pull-requests | PullRequestsPage, Table, SearchField, Pager [U4] |
| repositories | RepositoriesPage, Table, SearchField, Pager [U5] |
| log | LogPage, Table, SearchField [U6] |
| accounts | AccountsPage, Table, SearchField, Pager [U7] |
| settings | SettingsPage, the kind `model` of SettingsForm [U8] |
| queue | WaitingTable, FailedTable, Pager [U9] |
| overview | OverviewPage, Table, Pager [U10] |
| subscription | SubscriptionPage, Table, Pager [U11] |

## Risks / Trade-offs

- [The list of reviews reads all reviews to find the last ones] → The number of reviews is small for years, and the
  index by pull request exists. A test with 2,000 reviews guards the number of statements, not the time. [desc]
- [The search in the log reads every entry, and the log is kept without a limit] → The filters by period and repository
  narrow it. An index for texts can come later without a change of the API. [desc]
- [An interface that is open during the update asks for the old form] → A reload of the page fixes it. The interface and
  the API come from one image. [Q7]

## Migration Plan

- The usual start command builds the image and restarts the containers. There is no migration of the database, so the way
  back is the image of the version before. [desc]

## Assumptions & Open Questions

- The search waits 300 ms after the last key. [assumption]
- A search has at most 200 characters. [assumption]
- A list that the browser has in full can grow to some hundred entries without a problem. [assumption]
