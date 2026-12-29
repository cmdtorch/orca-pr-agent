# review-queue Specification

## Purpose

Runs the reviews one after another within the limits of the server, shows what waits, runs and failed, and lets a team
lead ask for, cancel and repeat a review.

## Requirements

### Requirement: Every review has one state
The server SHALL give each review one of the states `waiting`, `running`, `done`, `failed` or `cancelled`. A review
between two attempts is `waiting`. An attempt that the model refuses because of a used-up limit does not count: it adds
nothing to the number of attempts and brings no pause of 5 minutes.

#### Scenario: Successful review
- **WHEN** a waiting review starts and its result is published on GitHub
- **THEN** its state changes from `waiting` to `running` and then to `done`

#### Scenario: Attempt fails and attempts are left
- **WHEN** the first attempt of a review fails
- **THEN** its state is `waiting`, its number of attempts is 1 and it holds the error of the attempt
- **AND** the next attempt starts not earlier than 5 minutes after the failure

#### Scenario: Last attempt fails
- **WHEN** the third attempt of a review of one commit fails
- **THEN** its state is `failed` and it holds the error of the last attempt

#### Scenario: Nothing to review again
- **WHEN** a review that no team lead asked for starts, and the pull request got only a merge of the base branch since
  its last review
- **THEN** its state is `done` with the note "Only the base branch was merged in"
- **AND** it links to the last review on GitHub

#### Scenario: Requested review after a merge of the base branch
- **WHEN** a team lead asks for a review of a pull request that got only a merge of the base branch since its last review
- **THEN** a new review is published on GitHub and its state is `done`

#### Scenario: Limit refusal is not a failed attempt
- **WHEN** the model refuses the first attempt of a review because a limit of the subscription is used up
- **THEN** its state is `waiting` and its number of attempts is 0
- **AND** the next attempt starts when the limit allows it, without a pause of 5 minutes

### Requirement: A pull request is in the queue once
The server SHALL hold at most one waiting or running review for a pull request. A commit that arrives while the review
runs leads to one new waiting review after it.

#### Scenario: Commit during the review
- **WHEN** a pull request gets two new commits while its review runs
- **THEN** the running review finishes
- **AND** the queue then holds one waiting review of the last commit

#### Scenario: Commit between two attempts
- **WHEN** a review waits for its third attempt and the pull request gets a new commit
- **THEN** the queue holds one waiting review of the new commit with 0 attempts
- **AND** the earlier review is `cancelled` with the reason "A newer commit came" and keeps its attempts

#### Scenario: Attempt fails after a new commit
- **WHEN** the pull request gets a new commit while an attempt on the earlier commit runs, and the attempt fails
- **THEN** the review of the earlier commit is `cancelled` with the reason "A newer commit came", also after its third
  attempt
- **AND** the queue holds one waiting review of the new commit with 0 attempts

### Requirement: The rules are checked again at the start
The server SHALL check the selection rules again when a review starts that no team lead asked for. A pull request that a
rule covers by then is not reviewed.

#### Scenario: Pull request became a draft
- **WHEN** a pull request is changed to a draft while its review waits, and the review gets a free place
- **THEN** its state is `cancelled` with the reason "A skip rule covers the pull request"
- **AND** the reviewer is not asked

#### Scenario: Requested pull request was closed
- **WHEN** a requested review gets a free place and its pull request is closed, and no event reported the closing
- **THEN** its state is `cancelled` with the reason "The pull request was closed"
- **AND** the reviewer is not asked

#### Scenario: Requested review keeps running
- **WHEN** a requested review of a pull request with the label `no-review` gets a free place
- **THEN** the review runs

### Requirement: The order of the queue is fixed
The server SHALL start reviews that a team lead asked for first, in the order of the requests. It starts all other
reviews in the order in which they came into the queue. A review keeps its place between two attempts. A review that a
team lead moves to the front goes before all others, also before earlier requests.

#### Scenario: Order of arrival
- **WHEN** reviews of two repositories came into the queue one after the other and one place becomes free
- **THEN** the review that came first starts

#### Scenario: Several pull requests from one run of the timer
- **WHEN** one run of the timer finds the pull requests 7 and 3 of a repository
- **THEN** the review of 3 starts before the review of 7

#### Scenario: Requested review goes first
- **WHEN** two reviews wait and a team lead asks for a third one
- **THEN** the third one starts before the two others

#### Scenario: Two requests
- **WHEN** a team lead asks for a review of pull request 9 and then of pull request 4
- **THEN** the review of 9 starts before the review of 4

#### Scenario: Request ends a pause
- **WHEN** a review waits for the end of its quiet time or for its next attempt, a place is free, and a team lead asks
  for a review of the pull request
- **THEN** the review starts without the rest of the pause

#### Scenario: Quiet time does not hold others
- **WHEN** the first review of the queue waits for the end of its quiet time and a place is free
- **THEN** the next review starts

#### Scenario: Moved review goes before requests
- **WHEN** a team lead asked for reviews of the pull requests 9 and 4, and a team lead moves the waiting review of 7 to
  the front
- **THEN** they start in the order 7, 9, 4

### Requirement: The number of running reviews is limited
The server SHALL run at most `max_parallel` reviews at one time over all repositories, and at most one review of a
repository.

#### Scenario: All places are taken
- **WHEN** `max_parallel` is 2 and reviews of three repositories wait
- **THEN** two reviews run and one waits

#### Scenario: Two pull requests of one repository
- **WHEN** `max_parallel` is 2 and two reviews of one repository wait
- **THEN** one review runs and one waits

#### Scenario: Limit is raised
- **WHEN** a team lead changes `max_parallel` from 1 to 2 while one review runs and one of another repository waits
- **THEN** the waiting review starts without a restart of the server

### Requirement: A team lead sees the queue
The server SHALL list the waiting and running reviews and the failed reviews of the last 7 days. Each entry has the
repository, the number and title of the pull request, the state, the attempts, the time it came in, and the error.

#### Scenario: Queue with entries
- **WHEN** one review runs, one waits and one failed yesterday, and a team lead asks for the queue
- **THEN** the answer holds the three reviews with their states, running first, then waiting in the order in which they
  start, then failed

#### Scenario: Empty queue
- **WHEN** no review waits, runs or failed in the last 7 days
- **THEN** the answer is 200 with an empty list

### Requirement: A team lead asks for a review
The server SHALL put an open pull request into the queue when a team lead asks for it, also when a skip rule covers it
or its last commit is reviewed already.

#### Scenario: Requested review of a skipped pull request
- **WHEN** a team lead asks for a review of an open draft
- **THEN** the answer is 202 with the new waiting review
- **AND** the review is published when it is done

#### Scenario: Already in the queue
- **WHEN** a team lead asks for a review of a pull request that waits already
- **THEN** the answer is 200 with the waiting review, which now goes first
- **AND** its count of attempts is 0, and its earlier attempts can still be read
- **AND** the queue holds one entry for the pull request

#### Scenario: Review runs already
- **WHEN** a team lead asks for a review of a pull request whose review runs
- **THEN** the answer is 409 with the text "A review of this pull request is running"

#### Scenario: Closed pull request
- **WHEN** a team lead asks for a review of a closed pull request
- **THEN** the answer is 409 with the text "The pull request is not open"

#### Scenario: Unknown pull request
- **WHEN** a team lead asks for a review of a number that is not a pull request of the repository
- **THEN** the answer is 404

#### Scenario: Unknown repository
- **WHEN** a team lead asks for a review in a repository on which the App is not installed
- **THEN** the answer is 404

#### Scenario: Repository is off
- **WHEN** a team lead asks for a review in a repository that is off
- **THEN** the answer is 409 with the text "The repository is off"

### Requirement: A team lead cancels a review
The server SHALL stop a waiting or running review when a team lead cancels it. A cancelled review publishes nothing. A
new commit or a request of a team lead leads to a new review.

#### Scenario: Cancel a waiting review
- **WHEN** a team lead cancels a waiting review whose commit has no status of the bot
- **THEN** the answer is 200 and its state is `cancelled` with the login of the team lead
- **AND** the bot sets no commit status

#### Scenario: Cancel a running review
- **WHEN** a team lead cancels a running review
- **THEN** the answer is 202, its state is `cancelled` within 30 seconds and no review is published on GitHub
- **AND** the commit gets the status `error` with the text "The review was cancelled"
- **AND** the next waiting review starts

#### Scenario: Too late to cancel
- **WHEN** a team lead cancels a running review that GitHub has accepted already
- **THEN** the answer is 409 with the text "The review is published already"
- **AND** its state becomes `done`

#### Scenario: Cancel a finished review
- **WHEN** a team lead cancels a review in the state `done`, `failed` or `cancelled`
- **THEN** the answer is 409 with the text "The review is finished"

#### Scenario: Cancel an unknown review
- **WHEN** a team lead cancels a review that does not exist
- **THEN** the answer is 404

#### Scenario: New commit after a cancelled review
- **WHEN** a pull request whose review was cancelled gets a new commit
- **THEN** the queue holds a waiting review of the new commit

### Requirement: A cancelled review leaves no pending status
The server SHALL set the status `error` with the text "The review was cancelled" when a review ends as `cancelled` for
any reason and the bot's status of its commit is `pending`. Any other status stays as it is. A repository from which the
App was removed gets no status.

#### Scenario: Cancel between two attempts
- **WHEN** a team lead cancels a review that waits for its second attempt
- **THEN** the commit gets the status `error` with the text "The review was cancelled"

#### Scenario: Repository turned off between two attempts
- **WHEN** a team lead turns a repository off while a review in it waits for its second attempt
- **THEN** the commit gets the status `error` with the text "The review was cancelled"

#### Scenario: Commit has a final status
- **WHEN** a team lead cancels a waiting repeated review of a commit whose status is `failure`
- **THEN** the status of the commit stays `failure`

### Requirement: A team lead repeats a review
The server SHALL start a new review of the last commit of the pull request when a team lead repeats a finished review.
It has a fresh count of attempts, and the old one stays in the history. For the pull request the same conditions and
answers apply as when a team lead asks for a review.

#### Scenario: Repeat a failed review
- **WHEN** a team lead repeats a review in the state `failed`
- **THEN** the answer is 202 with a new waiting review that has 0 attempts
- **AND** the failed review can still be read

#### Scenario: Repeat a waiting review
- **WHEN** a team lead repeats a review in the state `waiting` or `running`
- **THEN** the answer is 409 with the text "The review is not finished"

#### Scenario: Repeat for a closed pull request
- **WHEN** a team lead repeats a failed review whose pull request is closed
- **THEN** the answer is 409 with the text "The pull request is not open"

#### Scenario: Repeat an old review
- **WHEN** a team lead repeats a finished review while a newer review of the pull request waits
- **THEN** the answer is 200 with the newer review, which now goes first
- **AND** the queue holds one entry for the pull request

#### Scenario: Repeat an unknown review
- **WHEN** a team lead repeats a review that does not exist
- **THEN** the answer is 404

### Requirement: The queue survives a restart
The server SHALL keep the queue when it stops. A review that the stop interrupted goes back to `waiting`, and the
interrupted run counts as one attempt.

#### Scenario: Restart with waiting reviews
- **WHEN** the server stops with two waiting reviews and starts again
- **THEN** both reviews are in the queue in the same order

#### Scenario: Restart during a review
- **WHEN** the server stops during the first attempt of a review and starts again
- **THEN** the review is `waiting` with 1 attempt and starts again without a request
- **AND** GitHub gets only one review of the commit

#### Scenario: Restart during the last attempt
- **WHEN** the server stops during the third attempt of a review, GitHub has no review of the commit, and the server
  starts again
- **THEN** the review is `failed` with the error "The server stopped during the review"
- **AND** the commit gets the status `error` with the text "The review failed"

#### Scenario: Restart right after publishing
- **WHEN** the server stops during the third attempt right after GitHub accepted the review, and starts again
- **THEN** the review is `done` and GitHub has only one review of the commit
- **AND** the commit gets the final status of that review
