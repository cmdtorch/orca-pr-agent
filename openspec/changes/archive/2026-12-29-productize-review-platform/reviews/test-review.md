# Test review — productize-review-platform

Verdict: READY

Round 2. No blocker and no major finding is open. T1, T2, T3 and T5 of round 1 are fixed. T4 stays open as minor.

What was checked in this round:

- T1: `test_the_scheduler_sends_the_tasks_with_a_schedule` runs the command `scheduler` and reads the messages in
  Redis. It fails when `run_scheduler` has no schedule source. `test_the_timer_runs_every_15_minutes` now reads the
  scheduler of `new_scheduler`, and it fails when that one has no schedule source.
- T2: `test_an_update_keeps_the_data` reads the rule and the review through the API, with exact values.
- T3: the four tests read `GET /api/v1/pull-requests` or `GET /api/v1/repositories` after the event or the timer.
- T5: `test_the_second_change_waits_for_the_first` fails without the table lock and without the row lock, each for its
  own path.

The breaks of T1 and T5 were made in a copy outside the repository. The named tests pass there without a break. The
full suite was not run in this round. The other tests were read in round 1 and not again: by the file times, the fix
changed only the five test files of T1, T2, T3 and T5.

| ID | Severity | Test | Scenario | Finding | Break it would miss | Suggested fix |
|---|---|---|---|---|---|---|
| T4 | minor | apps/api/tests/test_installation.py:234 | installation :: First start | The test of the real containers is skipped, because Docker is missing on this machine. The verification plan foresees it, and `test_the_first_start` proves the scenario with processes. | A Dockerfile that does not build, or a container without `git`, `gh` or `claude`. | Run this test once on a machine with Docker before the first installation, and name it in `apply-report.md`. |

## Human decision

<!-- Filled by the human when the verdict stays NOT-READY: which findings are accepted, why, by whom. -->
