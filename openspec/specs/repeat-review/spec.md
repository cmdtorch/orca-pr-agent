# repeat-review Specification

## Purpose

Describes what the bot does when a pull request changes after its review: what the reviewer sees, how earlier findings
and closed discussions count, and when no new review is needed.

## Requirements

### Requirement: The reviewer sees the history
In a repeat review the bot SHALL give the reviewer the last review, the changes since it, the discussion of the pull
request, and the rules for repeat reviews.

#### Scenario: Repeat review
- **WHEN** a reviewed pull request gets a new commit and is reviewed again
- **THEN** the reviewer gets the findings of the last review
- **AND** the reviewer gets a diff that holds the new commit and not the lines reviewed before
- **AND** the reviewer gets the rules for repeat reviews

#### Scenario: First review
- **WHEN** a pull request is reviewed for the first time
- **THEN** the reviewer gets no last review and no rules for repeat reviews

#### Scenario: Discussion
- **WHEN** the pull request has a line comment, a reply to it and a general comment
- **THEN** the reviewer gets all three with their authors and texts, and the reply names the comment it answers

### Requirement: A closed discussion names who closed it
The bot SHALL tell the reviewer, for each line comment, which person resolved its discussion. The reviewer decides with
the rules for repeat reviews whether the finding still counts.

#### Scenario: Closed discussion
- **WHEN** the user `anna` resolved the discussion of a finding that has a reply
- **THEN** the reviewer sees the finding's comment and the reply as resolved by `anna`

#### Scenario: Open discussion
- **WHEN** nobody resolved the discussion of a finding
- **THEN** the reviewer sees its comment as not resolved

#### Scenario: Closed discussions cannot be read
- **WHEN** GitHub does not answer the question about resolved discussions
- **THEN** the repeat review is published
- **AND** the reviewer sees every comment as not resolved

### Requirement: Earlier findings count in the verdict
The bot SHALL treat a pull request as not ready while the reviewer reports an earlier finding as still open. An earlier
finding that is fixed or answered does not count against it.

#### Scenario: Earlier finding is still open
- **WHEN** the reviewer says ready, reports no new findings and reports 1 earlier finding as open
- **THEN** the status is `failure` with the text "Not ready: see the review"
- **AND** the review lists the finding as "Still open"

#### Scenario: Earlier findings are settled
- **WHEN** the reviewer says ready, reports no new findings and reports one earlier finding as fixed and one as answered
- **THEN** the status is `success` with the text "No problems found"
- **AND** the review lists the findings as "Fixed" and "Answered"

### Requirement: A merge of the base branch needs no new review
The bot SHALL publish no new review when the pull request's own changes are the same as in the last review. The new
commit gets the status of the last verdict. A person can still ask for a review.

#### Scenario: Only the base branch was merged in
- **WHEN** a pull request with 1 major finding in its last review gets only a merge of the base branch
- **THEN** the bot asks the reviewer nothing and publishes no new review
- **AND** the new commit gets the status `failure` with the text "Not ready: 1 major" and the link to the last review

#### Scenario: Review of an unchanged pull request on request
- **WHEN** a person asks for a review of a pull request that did not change since its review
- **THEN** the bot publishes a new review

### Requirement: A stopped run publishes no second review
The bot SHALL find a review that GitHub accepted just before the bot stopped, and take it as the result.

#### Scenario: Bot stopped after publishing
- **WHEN** the bot stopped right after GitHub accepted the review, and the next run takes the same commit
- **THEN** GitHub has only one review of the commit
- **AND** the commit gets the final status of that review

### Requirement: An approval is taken back
The bot SHALL dismiss its own earlier approval when a repeat review does not approve the pull request again.

#### Scenario: Problem after an approval
- **WHEN** the bot approved a pull request and the repeat review of a new commit has a finding
- **THEN** the bot's approval is dismissed
- **AND** the new review is a comment and not an approval
