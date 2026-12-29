# review-triggers Specification

## Purpose

Brings pull requests into the review queue: at once when GitHub reports an event, and by a timer that finds what the
events missed.

## Requirements

### Requirement: Only genuine GitHub events are accepted
The server SHALL accept an event only when its signature matches the webhook secret of the GitHub App. It changes
nothing for any other request.

#### Scenario: Correct signature
- **WHEN** an event with a correct signature arrives
- **THEN** the server answers 202 before the review starts

#### Scenario: Wrong signature
- **WHEN** an event about a new pull request arrives with a wrong signature
- **THEN** the server answers 401
- **AND** the queue holds no entry for the pull request

#### Scenario: No signature
- **WHEN** an event arrives without a signature
- **THEN** the server answers 401

#### Scenario: Event of another kind
- **WHEN** an event with a correct signature is of a kind that the bot does not use
- **THEN** the server answers 202
- **AND** the queue does not change

### Requirement: An event puts the pull request into the queue
The server SHALL put a pull request into the queue when GitHub reports that it was opened, reopened, marked as ready
for review or got a new commit, and the selection rules of the bot select it.

#### Scenario: Opened pull request
- **WHEN** GitHub reports a new pull request that no skip rule covers
- **THEN** the queue holds a waiting review of it

#### Scenario: Skipped pull request in an event
- **WHEN** GitHub reports a new draft while `skip_drafts` is on
- **THEN** the queue holds no entry for it

#### Scenario: Draft marked as ready in an event
- **WHEN** GitHub reports that a skipped draft is ready for review
- **THEN** the queue holds a waiting review of it

#### Scenario: New commit in an event
- **WHEN** GitHub reports a new commit of a reviewed pull request and `quiet_minutes` is 5
- **THEN** the queue holds a waiting review of it that starts not earlier than 5 minutes after the commit was reported

#### Scenario: Second commit in the quiet time
- **WHEN** GitHub reports one more commit 3 minutes after the first one and `quiet_minutes` is 5
- **THEN** the queue holds one waiting review of the pull request
- **AND** it starts not earlier than 5 minutes after the second commit was reported

#### Scenario: Repeated delivery
- **WHEN** GitHub delivers the same event twice
- **THEN** the queue holds one entry for the pull request

#### Scenario: Repository is off
- **WHEN** GitHub reports a new pull request of a repository that is off
- **THEN** the server answers 202
- **AND** the queue holds no entry for it

### Requirement: A closed pull request leaves the queue
The server SHALL remove the waiting review of a pull request when GitHub reports that it was merged or closed. A
running review finishes.

#### Scenario: Closed while waiting
- **WHEN** GitHub reports that a pull request was closed whose review waits and whose commit has no status of the bot
- **THEN** the review has the state `cancelled` with the reason "The pull request was closed"
- **AND** the bot sets no commit status for it

#### Scenario: Closed while running
- **WHEN** GitHub reports that a pull request was merged while its review runs
- **THEN** the review goes on and its result is saved
- **AND** the list of open pull requests does not hold the pull request

### Requirement: A new repository is known at once
The server SHALL add a repository to its list when GitHub reports that the App was installed on it, and take it off
the list when GitHub reports that the App was removed. A new repository is on.

#### Scenario: App installed on a repository
- **WHEN** GitHub reports that the App was installed on a repository, and then a pull request is opened in it
- **THEN** the list of repositories holds the repository as on
- **AND** the queue holds a waiting review of the pull request

#### Scenario: Pull request older than the installation
- **WHEN** the App was installed on a repository with an open pull request
- **THEN** the queue holds no entry for the pull request

#### Scenario: App removed from a repository
- **WHEN** GitHub reports that the App was removed from a repository with a waiting review
- **THEN** the list of repositories does not hold the repository
- **AND** the review has the state `cancelled` with the reason "The repository was removed"
- **AND** the earlier reviews of the repository can still be read

#### Scenario: App removed during a review
- **WHEN** GitHub reports that the App was removed from a repository whose review runs
- **THEN** the review is stopped and has the state `cancelled` with the reason "The repository was removed"

### Requirement: A timer finds what the events missed
The server SHALL compare its data with GitHub every 15 minutes: the repositories of the App and the open pull requests
of each repository that is on. It puts every pull request that the selection rules select into the queue.

#### Scenario: Missed event
- **WHEN** a pull request was opened while the server was off, and the server runs again
- **THEN** the queue holds a waiting review of it at the latest 15 minutes after the start

#### Scenario: Pull request is already in the queue
- **WHEN** the timer finds a pull request that waits or runs already
- **THEN** the queue holds one entry for it

#### Scenario: Missed closing
- **WHEN** a pull request was closed while the server was off, and the timer runs
- **THEN** the list of open pull requests does not hold it
- **AND** its waiting review is `cancelled` with the reason "The pull request was closed"

#### Scenario: One repository cannot be read
- **WHEN** GitHub answers with an error for one of two repositories
- **THEN** the pull requests of the other repository are put into the queue
- **AND** the log holds a problem that names the repository that was not read

#### Scenario: Cancelled review is left alone
- **WHEN** the timer finds a pull request whose review of the last commit was cancelled by a team lead
- **THEN** the queue holds no new entry for it
