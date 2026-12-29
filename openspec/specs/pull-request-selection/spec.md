# pull-request-selection Specification

## Purpose

Decides which open pull requests of a repository get an automatic review, which are left alone, and when a review is
tried again.

## Requirements

### Requirement: New pull requests are reviewed
The bot SHALL select every open pull request that was never reviewed and that no skip rule covers. The quiet time
does not delay the first review.

#### Scenario: New pull request
- **WHEN** an open pull request was never reviewed and no skip rule covers it
- **THEN** the bot selects it for a review at once

#### Scenario: Several new pull requests
- **WHEN** pull requests 7 and 3 both wait for their first review
- **THEN** the bot selects 3 first and then 7

### Requirement: Drafts are skipped
The bot SHALL skip draft pull requests while the setting `skip_drafts` is on. It is on by default.

#### Scenario: Draft pull request
- **WHEN** a new pull request is a draft and `skip_drafts` is on
- **THEN** the bot does not select it

#### Scenario: Draft becomes ready
- **WHEN** a skipped draft is marked as ready for review with no new commit
- **THEN** the bot selects it

#### Scenario: Drafts allowed
- **WHEN** a new pull request is a draft and `skip_drafts` is off
- **THEN** the bot selects it

### Requirement: Skip rules by title, branch, label and author
The bot SHALL skip a pull request that matches a skip rule of the settings. Titles and branches are matched as regular
expressions with case ignored. Labels and authors are matched as exact names.

#### Scenario: Work in progress title
- **WHEN** the titles are "WIP: login", "[wip] login" and "Wiper blades", with the default settings
- **THEN** the bot selects only "Wiper blades"

#### Scenario: Skip label
- **WHEN** a pull request has the label `no-review`, with the default settings
- **THEN** the bot does not select it

#### Scenario: Bot author
- **WHEN** the author of a pull request is a bot account and `skip_bots` is on
- **THEN** the bot does not select it

#### Scenario: Listed author
- **WHEN** the author of a pull request is in `skip_authors`
- **THEN** the bot does not select it
- **AND** it selects a pull request of an author who is not in the list

#### Scenario: Base branch pattern
- **WHEN** `skip_base_branches` holds `^release/` and the pull request goes into `release/1.2`
- **THEN** the bot does not select it

#### Scenario: Head branch pattern
- **WHEN** `skip_head_branches` holds `^sync/` and the pull request comes from `sync/main`
- **THEN** the bot does not select it

#### Scenario: Wrong pattern
- **WHEN** `skip_titles` holds the wrong expression `[` and the correct expression `^docs`
- **THEN** the bot skips the title "Docs: typo"
- **AND** it selects the title "Fix login"

### Requirement: Old pull requests are left alone
The bot SHALL skip a never reviewed pull request that was opened before the bot found the repository, or whose number
is not above `review_prs_after`. A pull request that has a review already is not old.

#### Scenario: Opened before the repository was found
- **WHEN** a never reviewed pull request was opened before the bot found the repository
- **THEN** the bot does not select it

#### Scenario: Opened after the repository was found
- **WHEN** a never reviewed pull request was opened after the bot found the repository
- **THEN** the bot selects it

#### Scenario: Old pull request with a review
- **WHEN** a pull request was opened before the bot found the repository, has a review, and gets a new commit whose
  quiet time is over
- **THEN** the bot selects it

#### Scenario: Number limit
- **WHEN** `review_prs_after` is 10 and pull requests 10 and 11 were never reviewed
- **THEN** the bot selects only 11

### Requirement: New commits get one new review
The bot SHALL select a reviewed pull request again only when it has a new commit and no other commit came for
`quiet_minutes`.

#### Scenario: No new commit
- **WHEN** the last commit of a pull request is already reviewed
- **THEN** the bot does not select it

#### Scenario: Quiet time is not over
- **WHEN** a reviewed pull request got a new commit 1 minute ago and `quiet_minutes` is 5
- **THEN** the bot does not select it
- **AND** it reports that the quiet time ends in 4 minutes

#### Scenario: Quiet time is over
- **WHEN** a reviewed pull request got a new commit 6 minutes ago and `quiet_minutes` is 5
- **THEN** the bot selects it

#### Scenario: Another commit in the quiet time
- **WHEN** `quiet_minutes` is 5, a reviewed pull request got a commit 6 minutes ago and one more commit just now
- **THEN** the bot does not select it
- **AND** it reports that the quiet time ends in 5 minutes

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

### Requirement: A requested review ignores the skip rules
The bot SHALL review a pull request that a person asks for by its number, even when a skip rule covers it.

#### Scenario: Requested review of a draft
- **WHEN** a person asks for a review of a draft with the label `no-review`
- **THEN** the bot publishes a review of it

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
