# Spec Delta

## MODIFIED Requirements

### Requirement: The reviews are listed
The server SHALL list the pull requests that have a review, 50 on a page. Each entry has the repository, the number,
title and author of the pull request, the last review with its id, the time at which it came into the queue, its state,
verdict, risk and number of findings, the number of findings before it, the number of reviews, the sum of their tokens
and the link to GitHub. The filters are repository, author, and the state and the period of the last review.

#### Scenario: Several reviews of one pull request
- **WHEN** a pull request has a review with 7 findings and 200,000 tokens, a failed one with 100,000 tokens and then one
  with 3 findings and 212,000 tokens
- **THEN** the list has one entry for it, with the last review, 3 findings, 7 findings before it, 3 reviews and 512,000
  tokens

#### Scenario: First review of a pull request
- **WHEN** a pull request has one review with 3 findings
- **THEN** its entry has 3 findings, no number of findings before it and 1 review

#### Scenario: Cancelled review between two verdicts
- **WHEN** a pull request has a review with 7 findings, then a cancelled one and then one with 3 findings
- **THEN** the number of findings before the last review is 7, from the last earlier review with a verdict

#### Scenario: Last review has no verdict
- **WHEN** the last review of a pull request waits, runs, failed or was cancelled, and an earlier one was not ready
- **THEN** the entry has the state of the last review and no verdict, no risk and no number of findings

#### Scenario: Only the base branch was merged in
- **WHEN** a review is ready with 0 findings, the one before it had 2, and the last one is done with the note "Only the
  base branch was merged in"
- **THEN** the entry has the state "done", the verdict, the risk and the 0 findings of the ready review, and 2 findings
  before it

#### Scenario: Unknown tokens in the sum
- **WHEN** one review of a pull request has 100,000 tokens and the other has no number of tokens
- **THEN** the entry has 100,000 tokens, and without any number it has no number of tokens

#### Scenario: State of the last review
- **WHEN** a team lead asks for the state "failed", one pull request failed and was then reviewed, and the last review of
  another one failed
- **THEN** the answer holds only the second pull request

#### Scenario: Period of the last review
- **WHEN** a team lead asks for the period until 23 December, and a pull request has one review of 22 December and one of
  24 December
- **THEN** the answer does not hold this pull request

#### Scenario: Second page
- **WHEN** there are 60 pull requests with a review and a team lead asks for the second page
- **THEN** the answer holds the 10 pull requests with the oldest last reviews and the total 60

#### Scenario: Filter by repository
- **WHEN** a team lead asks for the reviews of one repository
- **THEN** the answer holds no pull request of another repository

#### Scenario: Nothing found
- **WHEN** no pull request matches the filter
- **THEN** the answer is 200 with an empty list and the total 0

### Requirement: The log is available
The server SHALL give the log of the bot, the newest first, 100 on a page, filtered by repository, period, "only
problems" and a part of the text. Every entry has a time, a text and, when it belongs to one, a repository. An action of
a team lead has the login. An entry is a problem when an operation of the bot failed or an event was refused.

#### Scenario: Only problems
- **WHEN** the log holds a started review and a failed attempt, and a team lead asks for problems only
- **THEN** the answer holds only the failed attempt

#### Scenario: Second page of the log
- **WHEN** the log holds 130 entries and a team lead asks for the second page
- **THEN** the answer holds the 30 oldest entries and the total 130

#### Scenario: Action of a team lead
- **WHEN** the team lead `anna` cancels a review
- **THEN** the log holds an entry with the login `anna`, the action and the pull request

#### Scenario: Part of the text
- **WHEN** a team lead asks for the entries with `SIGNATURE`, and one entry is "Event refused: wrong signature"
- **THEN** the answer holds only the entries with this word, in any letter case, and their total

#### Scenario: Oldest entries first
- **WHEN** a team lead asks for the log with the oldest first
- **THEN** the first entry of the answer is the oldest one that matches

## ADDED Requirements

### Requirement: The list of reviews is searched and sorted by the server
The server SHALL find the pull requests of the list of reviews by a part of the title, in any letter case, or a part of
`#` with the number. It SHALL sort them by the pull request, the author, the time and the findings of the last review,
the number of reviews or the tokens, in both directions. The pull request sorts by the repository and then by the number.

#### Scenario: Search by the number
- **WHEN** the numbers are 48, 481 and 1048 and a team lead searches for `#48`, and then for `48`
- **THEN** the answer holds 48 and 481, and then all three

#### Scenario: Order by the pull request
- **WHEN** the pull requests are `acme/b` #2, `acme/a` #10 and `acme/a` #9, and a team lead sorts by the pull request
- **THEN** the order is `acme/a` #9, `acme/a` #10 and `acme/b` #2

#### Scenario: Equal values
- **WHEN** 60 pull requests have the same number of findings and a team lead reads both pages sorted by the findings
- **THEN** each pull request is on exactly one of the pages

#### Scenario: Unknown column
- **WHEN** a request sorts by a column that the list does not offer
- **THEN** the answer is 422

### Requirement: A review names all reviews of its pull request
The server SHALL give with one review all reviews of its pull request, the newest first, each with its id, its number in
the order of time beginning with 1, its state, verdict, number of findings, commit and the time at which it came into
the queue. It also gives the sum of their tokens.

#### Scenario: Reviews of the pull request
- **WHEN** a team lead reads the second of three reviews of a pull request
- **THEN** the answer holds the reviews 3, 2 and 1 in this order and the sum of the tokens of all three

#### Scenario: Other pull requests are left out
- **WHEN** another repository has a pull request with the same number
- **THEN** the answer holds none of its reviews
