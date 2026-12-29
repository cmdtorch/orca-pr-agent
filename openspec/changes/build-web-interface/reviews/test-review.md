# Test review — build-web-interface

Verdict: READY

Scope: all 214 scenarios of the delta specs, by reading. No test was run. Every scenario with a planned automated level
has at least one marked test. The 17 excluded scenarios have their earlier tests. The four manual rows stay for QA. There
is no blocker and no major finding.

| ID | Severity | Test | Scenario | Finding | Break it would miss | Suggested fix |
|---|---|---|---|---|---|---|
| T1 | minor | apps/web/src/app/session.test.tsx:39 | web-app: Session ends during the work | The test lets 30 seconds pass between the press on "Accounts" and the check. In this time the request of `/status` also gets a 401 | An answer 401 to the data of the section is ignored. The team lead sees an error in the section for up to 30 seconds, and only the refresh of the state shows the sign-in page | Remove `passTime(30)`, or let `/status` still answer 200, so that only the request of the opened section gets the 401 |
| T2 | minor | apps/web/src/pages/queue/QueuePage.test.tsx:317 | subscription-limits: Notice without a name and a time | "The two windows keep the percentages of the last report" is not asserted on the page. Only the server part is, in `test_limits_api.py` (`test_a_refusal_without_a_name_after_a_report`), without the marker | The subscription page shows "100%" and "Used up" at both windows when the limit is `other` | In `SubscriptionPage.test.tsx`, play 42% and 63% with `hold: { limits: ['other'], until: null }`; assert the notice, "42%" and "63%" |
| T3 | minor | apps/api/tests/test_limit_wait.py:155 | subscription-limits: Running review at the limit | The other review is held at "published", when GitHub has its review already. If the server killed the process there, `recover` could find the published review, and the end result would be the same | The server kills the process of the other review at the limit, and the recovery hides it (the check of `RUNNING` can come too early to see it) | Also assert that `reviewer.calls("recover")` is empty and that `run` was called once for this review |
| T4 | minor | apps/web/src/pages/overview/OverviewPage.test.tsx:239, apps/web/src/pages/subscription/SubscriptionPage.test.tsx:218, 237, 247 | review-tokens: Tokens of a period, Tokens by repository, Only unknown tokens, Average with unknown tokens | The played server gives the finished sums and averages, so these tests prove only what the page shows. The calculation is proved well in `test_statistics.py:251` and `:267`, but those tests have no marker | None today. If somebody removes the unmarked server tests, a wrong sum or average passes and the trace stays complete | Add the four markers to the two tests in `test_statistics.py` |
| T5 | minor | apps/api/tests/test_limit_wait.py:461 | review-tokens: Tokens of one attempt | The test adds the four numbers itself and gives the stub the sum. The real addition is proved in `test_limits.py:62`, which has another marker | In this test: the reviewer leaves out the tokens of the cache | Add the marker to `test_limits.py:62` too |
| T6 | minor | apps/web/src/pages/queue/QueuePage.test.tsx:328 | subscription-limits: Notice after the reset | The scenario names both pages. The marker is only at the test of the subscription page; the test of the queue has none | None today. The trace does not show the proof for the queue | Add the marker to this test |
| T7 | minor | apps/web/src/ui/format.test.ts:63 | web-app: Device in another time zone | Only the format functions run in UTC+4. The tests of the pages use the time zone of the machine | On a machine in UTC: a page that formats a time by itself in local time passes | Set `TZ` to `Asia/Dubai` for the whole jsdom project |

Note: `apps/api/tests/test_installation.py:248` skips the test of the containers when the machine has no Docker. It
proves no scenario of this change. Run it on a machine with Docker before the installation.

## Human decision

<!-- Filled by the human when the verdict stays NOT-READY: which findings are accepted, why, by whom. -->
