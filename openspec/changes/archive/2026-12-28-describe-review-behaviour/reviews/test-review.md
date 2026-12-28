# Test review — describe-review-behaviour

Verdict: READY

Second and last review round. All 72 planned scenarios have a marked test, and no test is skipped or an expected
failure. The 77 tests pass on the unchanged bot. The reviewer also ran them on 53 broken copies of `prbot.py` (through
`PRBOT_UNDER_TEST`): 48 copies failed the tests, 5 passed. The 5 are T9, T10 and the three rules under "Outside the
scenarios". "Checked" below means that the break was run and all tests still passed.

There is no blocker and no major finding. The findings below are open and minor.

| ID | Severity | Test | Scenario | Finding | Break it would miss | Suggested fix |
|---|---|---|---|---|---|---|
| T9 | minor | tests/test_review_status.py:73, :81 | Finding below the confidence limit; Accepted settings | Each test that uses the limit has `min_confidence` 7, which is also the value in `config.json`. Another value is only read back from `prbot.CFG`. | Checked: the bot compares with a fixed 7 and never reads `min_confidence`. | In `test_accepted_settings_in_a_review`, set `min_confidence` to 10 in the file, or add a review with another limit. The findings have confidence 9, so expect them under "Not confirmed". |
| T10 | minor | tests/test_repository_settings.py:57 | Accepted settings | The test counts the published findings, but not the number that the reviewer is told in the prompt. | Checked: the prompt always says 8 findings, whatever the file sets. | Assert the sentence of `INSTRUCTIONS.md` with the number 2 in `call.prompt`. |
| T11 | minor | tests/test_review_status.py:132 | Own status is not a check | The scenario says that the bot's `pending` status is the only status of the commit. The test adds a passed `ci/build`, so it builds another state. The state of the scenario is covered by `test_ready_pull_request`, so no break is missed today. | None found: a bot that waits when there are no other checks fails other tests. | Remove the `foreign_status` line, or run the test with and without it as subtests. |

## Findings of the first round

| ID | Result | How it was checked |
|---|---|---|
| T1 | fixed | Three breaks of the commit statuses fail the tests: all dropped, `pending` taken as passed, the own status counted. |
| T2 | fixed | The stub now returns only the fields of the query. A query without `resolvedBy`, `login`, `isResolved` or `databaseId`, and `p` sent as text, each fail the tests. |
| T3 | fixed | Ignoring `diff_ignore`, `context_files` or `max_findings` fails the new test. T10 is the small rest. |
| T4 | fixed | A `tick` that never starts a worker, and one that always does, both fail. |
| T5 | fixed | `timed_out` or `cancelled` taken as passed fails. |
| T6 | fixed | `<=` in place of `<` fails. |
| T7 | fixed | Line comments on line 9999 fail. The stub also refuses an approval of the bot's own pull request, but no test uses that path. |
| T8 | accepted | The docstring of `Stopped` now states the limit, which was one of the two suggested fixes. A bot that saves its recovery data in a `finally` block would still pass. |

## Outside the scenarios

No scenario of this change promises these rules, so they do not count in the verdict. Checked: the tests pass when

- `project_rules` reads the rules from the pull request and not from the default branch;
- `claude` starts without `--restricted`;
- `may_approve` does not check that the pull request belongs to another person.

The first two are security rules, so a later change should describe them.

## Human decision

<!-- Filled by the human when the verdict stays NOT-READY: which findings are accepted, why, by whom. -->
