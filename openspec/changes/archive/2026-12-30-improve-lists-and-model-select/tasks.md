# Tasks

## 1. List of reviews and history on the server

Depends on: none
Area: apps/api/platform_api/records/routes.py, apps/api/tests/test_records.py, apps/api/tests/test_reviewed_list.py
Shared: database

- [x] 1.1 Write failing tests in `apps/api/tests/test_reviewed_list.py` for `review-records`: "Several reviews of one pull
  request", "First review of a pull request", "Cancelled review between two verdicts", "Last review has no verdict",
  "Only the base branch was merged in", "Unknown tokens in the sum", "State of the last review", "Period of the last
  review", "Second page", "Filter by repository" and "Nothing found". Verify that they fail.
- [x] 1.2 Group the answer of `GET /reviews` as design decision 1 says, and move the present tests of the list to the new
  form. Verify that the tests of 1.1 and `apps/api/tests/test_records.py` pass.
- [x] 1.3 Write failing tests for "Search by the number", "Order by the pull request", "Equal values" and "Unknown
  column", and on the server for `list-controls`: "Search over all pages", "Sort over all pages", "Entry without a value"
  and "Signs with a meaning in a search". Verify that they fail. Then add `search`, `sort` and `direction` as design
  decision 2 says and verify that they pass.
- [x] 1.4 Write failing tests for "Reviews of the pull request" and "Other pull requests are left out", and verify that
  they fail. Add `history` and `history_tokens` as design decision 3 says and verify that they pass.

## 2. Log on the server and the types of the interface

Depends on: 1
Area: apps/api/platform_api/records/routes.py, apps/api/tests/test_log.py, apps/web/src/api/, apps/web/src/test/answers.ts
Shared: database

- [x] 2.1 Write failing tests in `apps/api/tests/test_log.py` for "Part of the text" and "Oldest entries first", and
  verify that they fail.
- [x] 2.2 Add `search` and `direction` to `GET /log`. Verify that the tests of 2.1 pass, together with "Only problems",
  "Second page of the log" and "Action of a team lead".
- [x] 2.3 Generate `apps/web/src/api/schema.ts` anew, and change the types, the queries and the sample answers to the new
  form. Verify that `apps/api/tests/test_api_types.py` and `src/api/client.test.ts` pass.

## 3. Shared parts of the lists

Depends on: none
Area: apps/web/src/ui/
Shared: none

- [x] 3.1 Write failing tests in `src/ui/list.test.tsx` with a list of its own for `list-controls`: "Search and filter
  together", "Only spaces", "Sort by a text", "List with one page", "Change of the list opens page 1", "Page exists no
  more" and "Unknown sorting in the address". Verify that they fail.
- [x] 3.2 Add the sorting to `Table`, `search`, `sort` and `direction` to `useFilters`, the hook `useLocalList` and the
  `SearchField`, and let `Pager` draw nothing for one page, as design decision 4 says. Verify that the tests of 3.1,
  `src/ui/lists.test.tsx` and `src/ui/section.test.tsx` pass.
- [x] 3.3 Write a failing test in `src/ui/table.browser.test.tsx` for "Sort another list on a phone" and verify that it
  fails. Add "Sort by" and the button for the direction and verify that it passes, also without a horizontal scroll.

## 4. Pages of the reviews

Depends on: 2, 3
Area: apps/web/src/pages/reviews/
Shared: none

- [x] 4.1 Write failing tests in `src/pages/reviews/ReviewsPage.test.tsx` for `review-pages`: "One row for a pull request",
  "Findings without an earlier number", "Row without a verdict", "Row after a merge of the base branch", "Open the last
  review", "Filter the reviews", "Period with one day", "Filtered list is opened again", "Choices of the filters", "Next
  page of reviews", "Wrong period of reviews", "No review matches" and "Clear the filters of reviews", and for
  `list-controls`: "Search over all pages", "Signs with a meaning in a search", "Sort by a number", "Sort over all pages",
  "Entry without a value", "Columns of the reviews", "Reload of a changed list" and "Back from a review". Verify that
  the new ones fail.
- [x] 4.2 Build the `reviews` page per [01-reviews](sources/ui/01-reviews.png),
  [12-reviews-empty](sources/ui/12-reviews-empty.png) and [13-reviews-mobile](sources/ui/13-reviews-mobile.png). Verify
  that the tests of 4.1 pass.
- [x] 4.3 Write failing tests in `src/pages/reviews/ReviewPage.test.tsx` for "History of a pull request", "Details of the
  history", "Reviews without a verdict in the history", "Unknown tokens in the history", "Pull request with one review",
  "Open an earlier review", "Earlier review says so", "Last review has no notice", "Link from before this version" and
  "Back to the list from an earlier review". Verify that they fail.
- [x] 4.4 Build the history of the `review-details` page per [02-review-history](sources/ui/02-review-history.png),
  [03-review-earlier](sources/ui/03-review-earlier.png) and
  [14-review-history-mobile](sources/ui/14-review-history-mobile.png). Verify that the tests of 4.3 pass.
- [x] 4.5 Write a test in `src/pages/reviews/reviews.browser.test.tsx` for "Sort on a phone" and for both pages without a
  horizontal scroll. Verify that it passes at a width of 390 pixels.

## 5. Pull requests, repositories and accounts

Depends on: 2, 3
Area: apps/web/src/pages/pull-requests/, apps/web/src/pages/repositories/RepositoriesPage.tsx, apps/web/src/pages/repositories/RepositoriesPage.test.tsx, apps/web/src/pages/accounts/
Shared: none

- [x] 5.1 Write failing tests for `review-pages`: "Search the open pull requests", "Search the open pull requests by the
  number sign", "Filter the open pull requests" and "States of the filter", and for `list-controls`: "Sort the open pull
  requests", "Sort by the age after another column", "List with two pages", "Nothing matches" and "Clear the search".
  Verify that they fail.
- [x] 5.2 Build the `pull-requests` page per [04-pull-requests](sources/ui/04-pull-requests.png). Verify that the tests of
  5.1 pass, "Nothing matches" for this page.
- [x] 5.3 Write failing tests for `management-pages`: "Search a repository", "Repositories that are off", "Search an
  account" and "Blocked accounts", and for `list-controls`: "Sort the repositories", "Sort the accounts", "Pages of the
  repositories and accounts" and "Nothing matches" on both pages. Verify that they fail.
- [x] 5.4 Build the `repositories` page per [05-repositories](sources/ui/05-repositories.png) and the `accounts` page per
  [07-accounts](sources/ui/07-accounts.png). Verify that the tests of 5.3 pass.

## 6. Log, queue, overview and subscription

Depends on: 2, 3
Area: apps/web/src/pages/log/, apps/web/src/pages/queue/, apps/web/src/pages/overview/, apps/web/src/pages/subscription/
Shared: none

- [x] 6.1 Write failing tests for `management-pages`: "Search the log" and "Search the log without a result", and for
  `list-controls`: "Sort the log". Verify that they fail. Then change the `log` page per [06-log](sources/ui/06-log.png)
  and verify that they pass.
- [x] 6.2 Write failing tests for `list-controls`: "Sort the failed reviews", "Waiting reviews are not sorted", "List of
  the waiting reviews with two pages" and "Pages of the failed reviews". Verify that they fail. Then change the `queue`
  page per [09-queue](sources/ui/09-queue.png) and verify that they pass.
- [x] 6.3 Write failing tests for `list-controls`: "Sort the groups of the overview", "Pages of the groups", "Row with the
  sum" and "Row with the sum on two pages". Verify that they fail. Then change the `overview` page per
  [10-overview](sources/ui/10-overview.png) and the `subscription` page per
  [11-subscription](sources/ui/11-subscription.png) and verify that they pass.

## 7. Choice of the model

Depends on: none
Area: apps/web/src/ui/settings-form/, apps/web/src/pages/settings/
Shared: none

- [x] 7.1 Write failing tests in `src/pages/settings/SettingsPage.test.tsx` for `management-pages`: "Choose the model",
  "Field for the exact name", "Exact name of a model", "Model that is not in the choice", "Back from another model",
  "Wrong model on the page" and "Save the text settings". Verify that they fail.
- [x] 7.2 Add the kind `model` as design decision 5 says and build the `settings` page per
  [08-settings-model](sources/ui/08-settings-model.png), with the names `fable` and "Other" added. Verify that the tests of
  7.1 pass, together with "Save a common setting", "Choose the effort", "Remove a common setting", "Wrong common setting"
  and "Approval on the page".

## 8. Final checks

Depends on: 1, 2, 3, 4, 5, 6, 7
Area: unknown
Shared: database

- [x] 8.1 Run the `test-reviewer` subagent and fix its blocker and major findings. Verify that `reviews/test-review.md`
  says READY or that each finding is fixed.
- [x] 8.2 Write a test for "Columns of the other lists" that opens each page. Verify that it and
  `src/app/phone.browser.test.tsx` pass.
- [x] 8.3 Run the change's own test files, each with its one-file command, and `npm --prefix apps/web run check`, and fix
  what fails. Verify that all pass.
- [x] 8.4 Write `apply-report.md` as `openspec/protocols/apply.md` section 7 says. Verify it with
  `node openspec/tooling/checks/check-apply-report.mjs --change improve-lists-and-model-select`.
- [x] 8.5 Verify that `node openspec/tooling/checks/check-traceability.mjs --change improve-lists-and-model-select
  --markers` reports no error.

## Workflow follow-up

- After the last group comes the E2E stage of `openspec/protocols/e2e.md` with the real server on an empty test database.
