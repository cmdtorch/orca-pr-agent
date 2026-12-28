# Tasks

## 1. Test support and repository settings

Depends on: none
Area: tests/__init__.py, tests/support.py, tests/test_repository_settings.py, README.md
Shared: settings

- [x] 1.1 Write the shared test support in `tests/support.py`: a temporary copy of the bot, a stub GitHub, a stub reviewer and a local git repository with a pull request; verify with a smoke test that one review is published to the stub GitHub and nothing outside the temporary folder is read or written
- [x] 1.2 Write tests with scenario markers for every scenario of `repository-settings` and verify that `python3 -m unittest tests/test_repository_settings.py` passes
- [x] 1.3 Break each rule of `repository-settings` in a temporary copy of the bot and verify that its test fails
- [x] 1.4 Add a "Tests" section with the commands for one file and for all tests to `README.md` and verify that the one-file command runs as written

## 2. Pull request selection

Depends on: 1
Area: tests/test_pull_request_selection.py
Shared: none

- [x] 2.1 Write tests with scenario markers for every scenario of `pull-request-selection` and verify that `python3 -m unittest tests/test_pull_request_selection.py` passes
- [x] 2.2 Break each rule of `pull-request-selection` in a temporary copy of the bot and verify that its test fails

## 3. Review status

Depends on: 1
Area: tests/test_review_status.py
Shared: none

- [x] 3.1 Write tests with scenario markers for every scenario of `review-status` and verify that `python3 -m unittest tests/test_review_status.py` passes
- [x] 3.2 Break each rule of `review-status` in a temporary copy of the bot and verify that its test fails

## 4. Repeat review

Depends on: 1
Area: tests/test_repeat_review.py
Shared: none

- [x] 4.1 Write tests with scenario markers for every scenario of `repeat-review` and verify that `python3 -m unittest tests/test_repeat_review.py` passes
- [x] 4.2 Break each rule of `repeat-review` in a temporary copy of the bot and verify that its test fails

## 5. Final checks

Depends on: 1, 2, 3, 4
Area: openspec/changes/describe-review-behaviour/
Shared: none

- [x] 5.1 Run the `test-reviewer` subagent and fix its blocker and major findings; verify that `reviews/test-review.md` says READY
- [x] 5.2 Run the four test files, each with the one-file command, and verify that every test passes
- [x] 5.3 Write `apply-report.md` and verify it with `node openspec/tooling/checks/check-apply-report.mjs --change describe-review-behaviour`
- [x] 5.4 Run `node openspec/tooling/checks/check-traceability.mjs --change describe-review-behaviour --markers` and verify that it reports no error
