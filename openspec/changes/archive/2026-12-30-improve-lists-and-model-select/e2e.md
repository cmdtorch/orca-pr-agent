# E2E Stage

Mode: real backend
Tests: e2e/
Start: command `npm --prefix apps/web run build && exec uv run python apps/api/dev.py --empty --port 8917 --account e2e --reviewer-folder "$E2E_REVIEWER_FOLDER"`
Note: —

## Scenarios
- review-pages :: One row for a pull request
- review-pages :: History of a pull request
- review-pages :: Back to the list from an earlier review
- list-controls :: Search over all pages
- list-controls :: Sort over all pages
- management-pages :: Exact name of a model

## Screens
| Screenshot | Result | Differences | Reason |
|---|---|---|---|
| 01-reviews.png | no differences | — | — |
| 02-review-history.png | no differences | — | — |
| 03-review-earlier.png | accepted | the findings and the attempts in place of the sentence "The findings and the attempts of review 2 follow here, as on every review page." | the sentence is a note of the mock-up; accepted by the developer, 2026-12-30 |
| 04-pull-requests.png | accepted | no "6 of 62 shown in this mock-up"; all 50 rows of the page show | a note of the mock-up only; accepted by the developer, 2026-12-30 |
| 05-repositories.png | accepted | the rows are in the order of the name | the spec demands this order; accepted by the developer, 2026-12-30 |
| 06-log.png | accepted | mark "Problem" before a problem; the number of the pull request stands after the repository; other wording of the entries; the filters stand about 25 pixels further right | the page had this form before the change; accepted by the developer, 2026-12-30 |
| 07-accounts.png | accepted | the rows are in the order of the login | the spec demands this order; accepted by the developer, 2026-12-30 |
| 08-settings-model.png | accepted | "Skip titles" has the hint "one on each line" in place of "separated by commas", and a field for several lines | the page had this form before the change; accepted by the developer, 2026-12-30 |
| 09-queue.png | no differences | — | — |
| 10-overview.png | accepted | "Resets Thu 31 Dec at 09:00" in place of a comma before the time | the page had this form before the change; accepted by the developer, 2026-12-30 |
| 11-subscription.png | accepted | "900K" in place of "0.9M" | the page had this form before the change; accepted by the developer, 2026-12-30 |
| 12-reviews-empty.png | no differences | — | — |
| 13-reviews-mobile.png | no differences | — | — |
| 14-review-history-mobile.png | no differences | — | — |

## Pruning
Status: done
- keep: e2e/lists.spec.ts :: two reviews of a pull request are one row
- keep: e2e/lists.spec.ts :: the last of four reviews shows the history
- keep: e2e/lists.spec.ts :: the search finds a pull request of page 2
- keep: e2e/lists.spec.ts :: a team lead enters the exact name of a model
- delete: e2e/lists.spec.ts :: the way back from an earlier review keeps the filters — covered by apps/web/src/pages/reviews/ReviewPage.test.tsx:400
- delete: e2e/lists.spec.ts :: the sorting brings the most tokens from page 2 to the top — covered by apps/api/tests/test_reviewed_list.py:321, apps/web/src/pages/reviews/ReviewsPage.test.tsx:323
- delete: e2e/lists-screens.spec.ts :: image of 01-reviews — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 02-review-history — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 03-review-earlier — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 04-pull-requests — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 05-repositories — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 06-log — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 07-accounts — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 08-settings-model — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 09-queue — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 10-overview — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 11-subscription — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 12-reviews-empty — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 13-reviews-mobile — snapshot step
- delete: e2e/lists-screens.spec.ts :: image of 14-review-history-mobile — snapshot step
