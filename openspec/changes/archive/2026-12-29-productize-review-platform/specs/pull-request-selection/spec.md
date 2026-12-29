# Spec Delta

## ADDED Requirements

### Requirement: A cancelled commit is left alone
The bot SHALL NOT select a pull request by itself while the review of its last commit is cancelled by a team lead. A
review that ended because of a closing, a skip rule, a newer commit or a repository that was off does not count as cancelled here.

#### Scenario: Last commit was cancelled
- **WHEN** a team lead cancelled the review of the last commit of a pull request
- **THEN** the bot does not select the pull request

#### Scenario: New commit after the cancelling
- **WHEN** the review of a commit was cancelled by a team lead and then a new commit comes
- **THEN** the bot selects the pull request

#### Scenario: Reopened pull request
- **WHEN** the waiting review ended because the pull request was closed, and the pull request is reopened
- **THEN** the bot selects the pull request

## MODIFIED Requirements

### Requirement: A failed review is tried three times
The bot SHALL try a failed review again until one commit has three attempts. A new commit starts the count
again, and so does a team lead who asks for the review or repeats it.

#### Scenario: Attempts are left
- **WHEN** the review of a commit failed 2 times
- **THEN** the bot selects the pull request again

#### Scenario: No attempts are left
- **WHEN** the review of a commit failed 3 times
- **THEN** the bot does not select the pull request

#### Scenario: New commit after three failures
- **WHEN** the review of a never reviewed pull request failed 3 times and then a new commit comes
- **THEN** the bot selects the pull request

#### Scenario: Repeat after three failures
- **WHEN** the review of a commit failed 3 times and a team lead repeats it
- **THEN** the bot tries the review of this commit up to 3 more times
