# review-signals Specification

## Purpose

Shows the people of a pull request on GitHub that its review waits, runs or is late because of the subscription limit,
without a look into the product.

## Requirements

### Requirement: A reaction shows the state of the review
The bot SHALL react to a pull request with 👀 while its review waits and with 🚀 while it runs. It keeps at most one of
the two and sets it within 30 seconds after the change of the state. After the end of the review it has none.

#### Scenario: Review comes into the queue
- **WHEN** a pull request comes into the queue
- **THEN** it has the reaction 👀 of the bot within 30 seconds, also when the review does not start yet

#### Scenario: Review starts
- **WHEN** the review of a pull request with 👀 starts
- **THEN** the pull request has the reaction 🚀 of the bot and no 👀 of the bot

#### Scenario: Review ends
- **WHEN** a running review ends as done, failed or cancelled and no new one waits
- **THEN** the pull request has no reaction of the bot

#### Scenario: Attempt fails and the review waits again
- **WHEN** the first attempt fails and the review waits for the next one
- **THEN** the pull request has 👀 and no 🚀 of the bot

#### Scenario: Waiting review is cancelled
- **WHEN** a waiting review is cancelled and no new one waits
- **THEN** the pull request has no reaction of the bot

#### Scenario: New commit while the review waits
- **WHEN** a new commit takes the place of a waiting one
- **THEN** the pull request keeps 👀

#### Scenario: Reaction of a person
- **WHEN** a person has set 👀 on the pull request and the review starts
- **THEN** the reaction of the person stays

### Requirement: A late review is explained in a comment
The bot SHALL write one comment on every pull request whose review waits while a limit is used up, also on one that comes
in later. The comment says why the review is late and when it goes on. The bot deletes it when the review starts or
leaves the queue.

#### Scenario: Comment about the delay
- **WHEN** the weekly limit is used up until 31 December 09:00 UTC and reviews of 3 pull requests wait
- **THEN** each of them has one comment "⏳ The review is late: the limit of the Claude subscription is used up. It goes
  on after Thu 31 Dec, 09:00 UTC."
- **AND** the reaction 👀 stays

#### Scenario: Pull request during the delay
- **WHEN** a pull request comes into the queue while the limit is used up
- **THEN** it has this comment within 1 minute

#### Scenario: Comment without a time
- **WHEN** the reset time of the used-up limit is not known
- **THEN** the comment is "⏳ The review is late: the limit of the Claude subscription is used up. It goes on when the
  limit resets."

#### Scenario: Reset time changes
- **WHEN** a pull request has the comment and the queue now waits for a later reset time
- **THEN** the same comment has the new time, and there is no second comment

#### Scenario: Late review starts
- **WHEN** the review of a pull request with the comment starts
- **THEN** the comment is deleted and the reaction is 🚀

#### Scenario: Late review is cancelled
- **WHEN** a review of a pull request with the comment is cancelled and no new one waits
- **THEN** the comment and the reaction 👀 are deleted

#### Scenario: Restart with a comment
- **WHEN** the server stops and starts again while a pull request has the comment
- **THEN** the pull request still has one comment, and it is deleted when the review starts

### Requirement: A signal never stops a review
The bot SHALL go on with a review when GitHub refuses a reaction or a comment. It tries the signal again and writes the
problem to the log once.

#### Scenario: GitHub refuses the reaction
- **WHEN** GitHub refuses the reaction 🚀 and the review ends well
- **THEN** the review is published, and the log has one problem that names the pull request and the reaction

#### Scenario: GitHub refuses to delete the comment
- **WHEN** GitHub does not answer when the comment is deleted, and answers later
- **THEN** the comment is deleted then

#### Scenario: Comment was deleted by a person
- **WHEN** a person has deleted the comment and the review starts
- **THEN** the log has no problem about it

### Requirement: Signals can be switched off
The bot SHALL write no reaction and no comment when `dry_run` is on. An empty setting `reaction` switches only the
reactions off; every other value switches both reactions on.

#### Scenario: Signals in a dry run
- **WHEN** `dry_run` is on, a limit is used up and a pull request comes into the queue
- **THEN** the pull request has no reaction and no comment of the bot

#### Scenario: Reactions switched off
- **WHEN** `reaction` is empty, a limit is used up and a pull request comes into the queue
- **THEN** the pull request has the comment about the delay and no reaction of the bot

#### Scenario: App was removed
- **WHEN** the App is removed from a repository whose pull request has a reaction and a comment of the bot
- **THEN** the bot sends nothing more to this repository, and the log has no problem about it
