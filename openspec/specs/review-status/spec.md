# review-status Specification

## Purpose

Decides whether a pull request is ready to merge and shows the verdict as the commit status `pr-review`, so that
branch protection can ask for it.

## Requirements

### Requirement: The status shows the verdict
The bot SHALL set the commit status `pr-review` on the reviewed commit: `pending` while the review waits for the reset of
a used-up limit and while it runs, then `success` for a ready pull request or `failure` for one that is not ready. The
final status links to the review.

#### Scenario: Review in progress
- **WHEN** a review starts
- **THEN** the commit gets the status `pending` with the text "Review in progress" before the reviewer is asked

#### Scenario: Ready pull request
- **WHEN** the reviewer says ready and no fact speaks against it
- **THEN** the commit gets the status `success` with the text "No problems found" and the link to the review

#### Scenario: Pull request with findings
- **WHEN** the review has 1 critical finding and 2 minor findings
- **THEN** the commit gets the status `failure` with the text "Not ready: 1 critical, 2 minor" and the link to the
  review

#### Scenario: Not ready with no findings
- **WHEN** the reviewer says not ready and the review has no findings
- **THEN** the commit gets the status `failure` with the text "Not ready: see the review"

#### Scenario: Review waits for a limit
- **WHEN** a review waits and a limit is used up until 31 December 09:00 UTC
- **THEN** its commit gets the status `pending` with the text "⏳ Late: the subscription limit is used up. Goes on after
  31 Dec, 09:00 UTC" within 1 minute

#### Scenario: Review waits for a limit without a time
- **WHEN** a review waits and the reset time of the used-up limit is not known
- **THEN** its commit gets the status `pending` with the text "⏳ Late: the subscription limit is used up"

#### Scenario: Repeated review waits for a limit
- **WHEN** a repeated review of a commit with the status `failure` waits for the reset of a limit
- **THEN** the commit gets the status `pending` with the text about the delay, and the final status of the new review
  after it ends

#### Scenario: New commit during the delay
- **WHEN** a new commit takes the place of a commit whose review waits for the reset of a limit
- **THEN** the earlier commit gets the status `error` with the text "The review was cancelled"
- **AND** the new commit gets the status `pending` with the text about the delay

#### Scenario: Late review is cancelled by a team lead
- **WHEN** a team lead cancels a review whose commit has the status about the delay
- **THEN** the commit gets the status `error` with the text "The review was cancelled"

### Requirement: Facts can only lower the verdict
The bot SHALL treat a pull request as not ready when a fact of the review speaks against it, even when the reviewer
says ready. The bot never turns "not ready" into "ready".

#### Scenario: Ready with a finding
- **WHEN** the reviewer says ready and reports 1 minor finding
- **THEN** the status is `failure` with the text "Not ready: 1 minor"

#### Scenario: Diff not read in full
- **WHEN** the reviewer says ready, reports no findings and says that it did not read the whole diff
- **THEN** the status is `failure`

#### Scenario: High risk
- **WHEN** the reviewer says ready, reports no findings and rates the risk as high
- **THEN** the status is `failure`

#### Scenario: Finding below the confidence limit
- **WHEN** the reviewer says ready and its only finding, a minor one, has a confidence below `min_confidence`
- **THEN** the finding is in the review under "Not confirmed, please check"
- **AND** the status is `failure` with the text "Not ready: 1 minor"

### Requirement: A person must approve some clean pull requests
The bot SHALL add "; a person must approve" to the `success` text when a clean pull request changes a sensitive area
of `approve_block_sensitive`, changes more lines than `approve_max_changed_lines`, or has other checks that did not
pass.

#### Scenario: Sensitive area
- **WHEN** a clean pull request changes a file in `migrations/`
- **THEN** the status is `success` with the text "No problems found; a person must approve"

#### Scenario: Large pull request
- **WHEN** a clean pull request changes 501 lines and the limit is 500
- **THEN** the status is `success` with the text "No problems found; a person must approve"

#### Scenario: Pull request at the line limit
- **WHEN** a clean pull request changes 500 lines and the limit is 500
- **THEN** the status is `success` with the text "No problems found"

#### Scenario: Failed check
- **WHEN** another check of the commit of a clean pull request failed
- **THEN** the status is `success` with the text "No problems found; a person must approve"

#### Scenario: Checks do not finish
- **WHEN** another check of the commit still runs after `ci_wait_minutes`
- **THEN** the status is `success` with the text "No problems found; a person must approve"

#### Scenario: Checks cannot be read
- **WHEN** GitHub does not answer the question about the other checks
- **THEN** the status is `success` with the text "No problems found; a person must approve"

#### Scenario: Own status is not a check
- **WHEN** the only status of the commit is the `pending` status `pr-review` of the bot
- **THEN** the status becomes `success` with the text "No problems found"

### Requirement: A failed review gives an error status only at the end
The bot SHALL set the status `error` when the third attempt on one commit fails. An earlier failure leaves the status
as it is. A request of a team lead starts the count again.

#### Scenario: First attempt fails
- **WHEN** the first attempt fails after the review started
- **THEN** the status of the commit stays `pending`

#### Scenario: Third attempt fails
- **WHEN** the third attempt on one commit fails
- **THEN** the commit gets the status `error` with the text "The review failed"

#### Scenario: Failure after a request
- **WHEN** two attempts on a commit failed, a team lead asks for the review, and the next attempt fails
- **THEN** the status of the commit stays `pending`
- **AND** two more attempts are left

### Requirement: No status without a real review
The bot SHALL set no commit status when `dry_run` is on, when `status_check` is empty, or when it skips the pull
request.

#### Scenario: Dry run
- **WHEN** `dry_run` is on and a review ends
- **THEN** the bot writes no status and no review to GitHub

#### Scenario: Status switched off
- **WHEN** `status_check` is empty and a review ends
- **THEN** the review is published and the commit has no status of the bot

#### Scenario: Skipped pull request
- **WHEN** the bot works through a repository whose only pull request is a draft
- **THEN** the commit of the draft has no status of the bot
