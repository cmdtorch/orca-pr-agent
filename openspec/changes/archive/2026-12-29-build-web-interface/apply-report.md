# Apply Report

## Manual checks

### subscription-limits :: Limits after a review
Reason: cannot be automated: the check needs the real token of the subscription (`claude setup-token`), and the form of the report is not documented
Steps: install the product with the real token; let the bot do one real review; open the page "Subscription"
Expected: the page shows the percentage and the reset time of the 5-hour window and of the week, as the account of the subscription shows them, and the review shows its tokens

### review-signals :: Review starts
Reason: cannot be automated: the check needs the real rights of the GitHub App for reactions
Steps: open a pull request in a repository with the installed App; look at it while the review waits, while it runs and after it ends
Expected: 👀 while the review waits, 🚀 in its place while it runs, and no reaction of the bot after the end

### subscription-limits :: Refused because of a limit
Reason: cannot be automated: a real limit cannot be used up on demand
Steps: when the subscription reaches a limit for the first time, open the queue, the subscription page and the review that the model refused
Expected: the review waits again at its place, its attempt does not count, both pages show the notice, and the queue goes on by itself after the reset

### review-signals :: Comment about the delay
Reason: cannot be automated: the check needs the real GitHub App and a used-up limit
Steps: at the same limit open a pull request whose review waits; look at it again after the reset
Expected: one comment with ⏳ and the time, and a pending status with the same information; both go away when the review starts

## Not verified automatically

None.

## Weakened tests

None.

## Subagent runs

- fix: start without Docker (`apps/api/dev.py`) — — opus — 22 tests pass
- 2. Database — 2.1–2.2 — opus — tests pass
- 1. Project of the interface and its files on the server — 1.1–1.5 — opus — tests pass
- 3. Tokens and limits from the reviewer — 3.1–3.3 — opus — tests pass
- 4. Signals of the reviewer — 4.1–4.3 — opus — tests pass
- 5. The queue waits for a limit — 5.1–5.4 — opus — tests pass
- 6. Data for the pages — 6.1–6.4 — opus — tests pass
- fix: a race in `test_limit_wait.py` — — opus — tests pass
- 7. Queue for the pages — 7.1–7.3 — opus — tests pass
- 9. Frame of the interface — 9.1–9.5 — opus — tests pass
- 10. Queue page — 10.1–10.4 — opus — tests pass
- 13. Repositories and settings — 13.1–13.5 — opus — tests pass
- 14. Log and accounts — 14.1–14.5 — opus — tests pass
- 12. Overview and subscription — 12.1–12.4 — opus — tests pass
- 11. Reviews and pull requests — 11.1–11.5 — opus — tests pass
- 8. Signals on GitHub — 8.1–8.4 — opus — tests pass
- fix: phone test and shared styles — 15.2 — opus — tests pass
- fix: findings of the test review — — opus — tests pass
- own tests — — opus — 1 test fails: `test_term_to_the_group_ends_the_reviewer_and_claude`; the other files pass
- fix: a thread of the stub server stayed alive — — opus — tests pass
- own tests (`tests/test_bridge.py`) — — opus — every test passes
- fix: E2E tests and the comparison of the screens — — opus — 11 E2E tests pass
- fix: GitHub Actions — — opus — tests pass
- CI on GitHub (commit 3cc6d05) — — — every job passes, also the build and the start of the containers

## Notes for the review

Additions to the design:

- `apps/api/dev.py` starts the product without Docker, with stubs of GitHub and the model. The developer chose this way.
- `subscription_limits.reported` tells a reported percentage from a refusal. The scenario "Limit is used up before the first report" needs it.
- `.github/workflows/ci.yml` runs all tests and builds the containers. The developer asked for it.

Known limits:

- In a repeated review the model can read the comment about the delay when GitHub has not deleted it yet.
- A reaction can stay on GitHub in one rare case: the worker stops during its first call for a pull request, and the review is cancelled before the worker starts again.
- `/status` is loaded every 30 seconds, so the notice about a used-up limit can come up to 30 seconds late.
- `prbot.py work` and `tick`, started by hand, still count a refusal because of a limit as an attempt. The server does not use them.
