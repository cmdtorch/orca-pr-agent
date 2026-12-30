# Test review — improve-lists-and-model-select

Verdict: READY

Round 1. All scenarios of the change have a marked test, and every marked test was read in full. No blocker and no major
finding. No test is skipped or expected to fail. Test runs of this review: `test_reviewed_list.py` and `test_log.py` 64
passed; `npm --prefix apps/web test` 486 passed. The planned E2E tests do not exist yet and are not judged here.

| ID | Severity | Test | Scenario | Finding | Break it would miss | Suggested fix |
|---|---|---|---|---|---|---|
| T1 | minor | apps/web/src/ui/list.test.tsx:305 | Unknown sorting in the address | the scenario opens the reviews; the test opens a list made for the test, not the page | the page of the reviews accepts a column that the server does not know, and shows the error 422 in place of the list | open `/reviews?sort=price&direction=asc` in `ReviewsPage.test.tsx` and assert the first request `{ sort: 'queued_at', direction: 'desc', page: '1' }` and the `aria-sort` of "Last review" |
| T2 | minor | apps/web/src/pages/repositories/RepositoriesPage.test.tsx:182, apps/web/src/pages/accounts/AccountsPage.test.tsx:289 | Search a repository; Search an account (requirement "The view of a list is a part of the address") | no test of these two pages asserts the address | the repositories or accounts keep the search, the filter or the order only in the page: a reload loses them and all tests pass | open each page with a search, a state and a sorting in the address and assert the rows and the fields |
| T3 | minor | apps/web/src/ui/table.browser.test.tsx:62 | Sort another list on a phone | the list is made for the test; the only real page with "Sort by" in a browser test is the reviews | a page whose styles hide "Sort by", or push it out of the screen, on a phone passes | add one real page, for example the open pull requests, at 390 pixels and assert the options and the first order |
| T4 | minor | apps/api/tests/test_reviewed_list.py:306 | Unknown column | the status and the field are asserted, the message is not | an empty or misleading error text passes | assert the text of the error for `sort=risk` too |
| T5 | minor | apps/web/src/ui/list.test.tsx:192 | Sort by a text (requirement "Lists can be sorted") | the direction is asserted only as `aria-sort`; the arrow comes from the styles and no test reads it | swapped or missing arrows in `styles.css` pass, so a person who sees the page gets the wrong direction | in `table.browser.test.tsx` assert the `::after` content of the title for both directions |

## Human decision

<!-- Filled by the human when the verdict stays NOT-READY: which findings are accepted, why, by whom. -->
