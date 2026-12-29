# Spec Delta

## MODIFIED Requirements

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
