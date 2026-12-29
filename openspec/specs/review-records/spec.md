# review-records Specification

## Purpose

Gives team leads the data about the work of the bot: each review in full, the list of reviews, statistics, open pull
requests and the log.

## Requirements

### Requirement: One review can be read in full
The server SHALL give for one review the repository, the pull request, the commit, the state, the verdict, the risk,
the summary, all findings, the attempts with their errors, the duration, the model and the link to GitHub.

#### Scenario: Finished review
- **WHEN** a team lead reads a finished review with 1 critical and 2 minor findings
- **THEN** the answer holds the verdict "not ready" and the 3 findings
- **AND** each finding has its severity, category, confidence, title, text, file and line

#### Scenario: Finding that was not confirmed
- **WHEN** a finding has a confidence below `min_confidence`
- **THEN** the review holds the finding marked as not confirmed

#### Scenario: Failed review
- **WHEN** a team lead reads a review that failed three times
- **THEN** the answer holds the three attempts, each with its start time and its error
- **AND** it holds no verdict and no findings

#### Scenario: Unknown review
- **WHEN** a team lead reads a review that does not exist
- **THEN** the answer is 404

### Requirement: The progress of a review is visible
The server SHALL save the time of each step of a review: `queued`, `started`, `code ready`, `reviewer asked`,
`reviewer answered`, `published`.

#### Scenario: Running review
- **WHEN** a team lead reads a review whose reviewer was asked and has not answered
- **THEN** the answer holds the times of `queued`, `started`, `code ready` and `reviewer asked` and no later step

#### Scenario: Second attempt
- **WHEN** the first attempt of a review failed and the second one published the review
- **THEN** the answer holds the steps of each attempt separately

### Requirement: The reviews are listed
The server SHALL list the reviews, 50 on a page, and filter them by repository, author, state and period. The time at
which a review came into the queue decides the order, the newest first, and the period. Each entry has the repository,
the number, title and author of the pull request, this time, the state, the verdict, the risk, the number of findings
and the link to GitHub.

#### Scenario: Second page
- **WHEN** there are 60 reviews and a team lead asks for the second page
- **THEN** the answer holds the 10 oldest reviews and the total 60

#### Scenario: Filter by repository
- **WHEN** a team lead asks for the reviews of one repository
- **THEN** the answer holds no review of another repository

#### Scenario: Nothing found
- **WHEN** no review matches the filter
- **THEN** the answer is 200 with an empty list and the total 0

### Requirement: Statistics for a period
The server SHALL give statistics for the last 1 to 365 calendar days in UTC, today included, 30 when no number is
given, for all repositories or for one. A review counts on the day on which it was published on GitHub.

#### Scenario: Totals
- **WHEN** in the period there are 4 published reviews of 3 pull requests with 5 findings, and 1 of the reviews is ready
- **THEN** the answer holds 4 reviews, 3 pull requests, 5 findings and 25 percent of reviews with no problems

#### Scenario: Times
- **WHEN** a team lead asks for the statistics
- **THEN** the answer holds the median time from opening to the first review, for the reviewed pull requests that were
  opened in the period
- **AND** the median time from opening to the merge, for the pull requests that were merged in the period
- **AND** the median duration of the reviews that were published in the period

#### Scenario: Border of the period
- **WHEN** a team lead asks for 1 day, and one review was published today at 00:00 UTC and one yesterday at 23:59 UTC
- **THEN** the answer holds 1 review

#### Scenario: Review that was not published
- **WHEN** the period has one failed, one cancelled and one published review
- **THEN** the answer holds 1 review

#### Scenario: Groups
- **WHEN** a team lead asks for the statistics
- **THEN** the answer holds the number of reviews for each day of the period, the days without reviews included
- **AND** it holds the number of findings for each severity and each category
- **AND** it holds, for each repository and each author, the reviews, the pull requests, the open pull requests, the
  findings, the critical findings and the ready reviews

#### Scenario: No data
- **WHEN** the period has no reviews
- **THEN** the totals are 0 and the medians and the percentage are empty

#### Scenario: Wrong period
- **WHEN** a team lead asks for the statistics of 0 or 366 days
- **THEN** the answer is 422

### Requirement: Open pull requests are listed
The server SHALL list the open pull requests of all repositories that are on, the oldest first. Each one has its title,
author, age, link and one of the states `draft`, `no review yet`, `ready` and `not ready`. The last published review
decides between `ready` and `not ready`, also when newer commits exist.

#### Scenario: States of open pull requests
- **WHEN** there are a draft, a pull request without a review, one with a ready review and one with a finding
- **THEN** their states are `draft`, `no review yet`, `ready` and `not ready`

#### Scenario: Draft with a review
- **WHEN** a reviewed pull request is changed to a draft
- **THEN** its state is `draft`

#### Scenario: New commit after a review
- **WHEN** a pull request with a ready review gets a new commit that has no review yet
- **THEN** its state is `ready`
- **AND** the entry says that the last commit is not reviewed

#### Scenario: Failed review after a published one
- **WHEN** the last published review found a problem and a later review failed or was cancelled
- **THEN** the state of the pull request is `not ready`

#### Scenario: Only a failed review
- **WHEN** the only review of a pull request failed
- **THEN** its state is `no review yet`

### Requirement: The log is available
The server SHALL give the log of the bot, the newest first, 100 on a page, filtered by repository, period and "only
problems". Every entry has a time, a text and, when it belongs to one, a repository. An action of a team lead has the
login. An entry is a problem when an operation of the bot failed or an event was refused.

#### Scenario: Only problems
- **WHEN** the log holds a started review and a failed attempt, and a team lead asks for problems only
- **THEN** the answer holds only the failed attempt

#### Scenario: Second page of the log
- **WHEN** the log holds 130 entries and a team lead asks for the second page
- **THEN** the answer holds the 30 oldest entries and the total 130

#### Scenario: Action of a team lead
- **WHEN** the team lead `anna` cancels a review
- **THEN** the log holds an entry with the login `anna`, the action and the pull request

### Requirement: Secrets are not shown
The server SHALL replace the access tokens of GitHub and of the model, the webhook secret and passwords with `***` in
every error and log entry before it saves them.

#### Scenario: Token in an error
- **WHEN** an attempt fails with an error text that holds the current GitHub access token
- **THEN** the saved error holds `***` in the place of the token

### Requirement: Records are kept without a limit
The server SHALL NOT delete reviews, findings or log entries by itself.

#### Scenario: Old review
- **WHEN** a review is 400 days old
- **THEN** a team lead can read it in full

#### Scenario: Removed repository
- **WHEN** the App was removed from a repository
- **THEN** a team lead can read the earlier reviews of the repository
