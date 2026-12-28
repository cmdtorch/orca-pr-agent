# Proposal

## Why

The bot has no automated test: every rule was checked by hand, and the rules live only in the code. A change to the
code can break a rule without anybody noticing. The rules must be written down as scenarios, each with a test.

## What Changes

- Write the current behaviour of the bot as specifications, in four areas: which pull requests get a review, how the
  `pr-review` status is decided, what a repeat review does, and which settings a repository can change itself.
- Add an automated test for every scenario. The tests need no network, no GitHub account, no Claude sign-in and no
  installed package: only `python3` and `git`.
- Add the test commands to `README.md`.
- The behaviour of the bot does not change. When a test shows that the code contradicts a scenario, the difference is
  reported to the developer and not fixed silently.

Out of scope:

- when the bot approves a pull request (`approve_others`), except that a repeat review takes an approval back;
- the text layout of the review, line placement and suggestions;
- finding repositories through the GitHub App, the dashboard, the statistics and the reports;
- the quality of the model's answers: the tests replace the model with a stub.

## Capabilities

### New Capabilities

- `pull-request-selection`: which open pull requests get a review, which are skipped, and when a review is tried again.
- `review-status`: how the verdict is decided and which `pr-review` commit status it gives.
- `repeat-review`: what happens when a reviewed pull request changes, with earlier findings and closed discussions.
- `repository-settings`: which settings a repository sets in its own `.pr-review.json`, their limits and their order.

### Modified Capabilities

None.

## Impact

- New folder `tests/` with test files and shared test support.
- `README.md`: a section on running the tests.
- `auto-review/prbot.py` is not changed.
- No new dependency: the tests use the `unittest` module of Python.

## Clarifications

- Are there UI mockups for this change? "Нет макетов" (developer, 2026-12-28).
- What to do after the plan? "Сразу писать тесты" (developer, 2026-12-28): apply starts in the same chat.
