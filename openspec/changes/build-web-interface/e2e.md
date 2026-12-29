# E2E Stage

Mode: real backend
Tests: e2e/
Start: command `npm --prefix apps/web run build && exec uv run python apps/api/dev.py --empty --port 8917 --account e2e --reviewer-folder "$E2E_REVIEWER_FOLDER"`
Note: —

## Scenarios
- web-app :: Sign-in on the page
- web-app :: Link without a session
- web-app :: Sign-out on the page
- review-pages :: Request in the dialog
- review-pages :: Move a review to the front
- review-pages :: Cancel a waiting review on the page
- management-pages :: Turn a repository off on the page
- management-pages :: Save rules
- management-pages :: Block an account on the page
- subscription-limits :: Notice on the queue
- subscription-limits :: Notice on the subscription page

## Screens
| Screenshot | Result | Differences | Reason |
|---|---|---|---|
| 01-sign-in.png | no differences | — | — |
| 02-overview-light.png | accepted | "Resets Thu 31 Dec at 09:00" in place of a comma before the time | the spec demands it; accepted by the developer, 2026-12-29 |
| 02-overview-mobile.png | accepted | "Resets Thu 31 Dec at 09:00" in place of a comma before the time | the spec demands it; accepted by the developer, 2026-12-29 |
| 02-overview.png | accepted | "Resets Thu 31 Dec at 09:00" in place of a comma before the time | the spec demands it; accepted by the developer, 2026-12-29 |
| 03-queue-mobile.png | accepted | "Cancel" of a running review is a little wider | accepted by the developer, 2026-12-29 |
| 03-queue.png | no differences | — | — |
| 04-request-review.png | no differences | — | — |
| 05-reviews.png | no differences | — | — |
| 06-review-done.png | no differences | — | — |
| 07-review-failed.png | accepted | the block with author, commit, duration, model, tokens and attempts is added | the spec demands it; accepted by the developer, 2026-12-29 |
| 08-pull-requests.png | accepted | no "6 of 15 shown in this mock-up" | a text of the mock-up only; accepted by the developer, 2026-12-29 |
| 09-repositories.png | no differences | — | — |
| 10-repository-rules.png | no differences | — | — |
| 11-subscription.png | accepted | "900K" in place of "0.9M" | the spec demands it; accepted by the developer, 2026-12-29 |
| 12-log.png | accepted | mark "Problem" before a problem; the number of the pull request stands after the repository | the spec demands the mark; accepted by the developer, 2026-12-29 |
| 13-settings.png | no differences | — | — |
| 14-accounts.png | no differences | — | — |
| 15-new-account.png | no differences | — | — |
| 16-new-password.png | no differences | — | — |
| 17-change-password.png | no differences | — | — |
| 18-overview-loading.png | no differences | — | — |
| 19-overview-empty.png | no differences | — | — |
| 20-overview-error.png | no differences | — | — |
| 21-queue-loading.png | no differences | — | — |
| 22-queue-empty.png | no differences | — | — |
| 23-queue-limit.png | accepted | the error of the failed attempt shows also during the limit | the spec demands it; accepted by the developer, 2026-12-29 |
| 24-queue-cancel.png | no differences | — | — |
| 25-reviews-empty.png | no differences | — | — |
| 26-review-loading.png | no differences | — | — |
| 27-pulls-empty.png | no differences | — | — |
| 28-repositories-empty.png | no differences | — | — |
| 29-repositories-off.png | no differences | — | — |
| 30-subscription-empty.png | no differences | — | — |
| 31-subscription-limit.png | accepted | "900K" in place of "0.9M" | the spec demands it; accepted by the developer, 2026-12-29 |
| 32-log-empty.png | no differences | — | — |
| 33-accounts-block.png | no differences | — | — |
