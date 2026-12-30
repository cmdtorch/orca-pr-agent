# Spec Delta

## MODIFIED Requirements

### Requirement: The list of reviews can be filtered
The interface SHALL list the pull requests with a review, one row for each, the newest last review first, with author,
time, state, verdict, risk and findings of the last review, the number of reviews and the sum of their tokens. The
filters are repository, author, and the state and a period of days of the last review. They are empty at first and part
of the address.

#### Scenario: Filter the reviews
- **WHEN** a team lead chooses a repository, an author, the state "Failed" and a period
- **THEN** the list and its total hold only the pull requests whose last review matches all of them, and page 1 shows

#### Scenario: Period with one day
- **WHEN** a team lead sets only "From" to 23 December, or only "To"
- **THEN** the list holds the pull requests with a last review from 23 December until now, or until this day, the day included

#### Scenario: Filtered list is opened again
- **WHEN** a team lead opens a review from a filtered list and goes back
- **THEN** the list has the same filters and the same page

#### Scenario: Choices of the filters
- **WHEN** a team lead opens the filters of repository and author
- **THEN** they offer every repository and every author that the product knows, also a repository without the App now

#### Scenario: Next page of reviews
- **WHEN** 112 pull requests match and a team lead presses "Next" on page 1
- **THEN** the list shows "51–100 of 112", and "Previous" leads back to "1–50 of 112"
- **AND** "Previous" cannot be pressed on page 1 and "Next" cannot be pressed on page 3

#### Scenario: Wrong period of reviews
- **WHEN** the first day is after the last day
- **THEN** the page shows "The first day is after the last day" at the filter and keeps the list that is on the screen

#### Scenario: No review matches
- **WHEN** no pull request matches the search and the filters
- **THEN** the page shows "No reviews found", "No review matches these filters." and the button "Clear filters"

#### Scenario: Clear the filters of reviews
- **WHEN** a team lead presses "Clear filters"
- **THEN** the search and all filters are empty and the list shows all pull requests with a review

#### Scenario: One row for a pull request
- **WHEN** a pull request has a review with 7 findings and then one with 3 findings, with 512,000 tokens together
- **THEN** the list has one row for it with the time of the last review, "7 → 3" as the findings, 2 reviews and "512K"
- **AND** the title of the card is the number of pull requests, for example "61 pull requests"

#### Scenario: Findings without an earlier number
- **WHEN** a pull request has one review with 3 findings
- **THEN** its row shows "3" as the findings

#### Scenario: Row without a verdict
- **WHEN** the last review of a pull request runs
- **THEN** its row shows "Running" and "—" as verdict, risk and findings

#### Scenario: Row after a merge of the base branch
- **WHEN** a pull request was ready with a low risk and 0 findings, and then only its base branch was merged in
- **THEN** its row shows "Done", "Ready", "Low" and "0"

#### Scenario: Open the last review
- **WHEN** a team lead presses a pull request in the list
- **THEN** the page of its last review opens

## ADDED Requirements

### Requirement: The page of a review shows the history of the pull request
The interface SHALL show on the page of a review all reviews of its pull request, the newest first, each with its number,
its verdict or else its state, its findings, its time and its commit, and the sum of the tokens. Each one opens its page.
The open one is marked.

#### Scenario: History of a pull request
- **WHEN** a team lead opens the last review of a pull request with 4 reviews, where review 3 failed and review 2 was not
  ready with 7 findings
- **THEN** the page shows "4 reviews of this pull request", "Review 3" with "Failed" and "No result", and "Review 2" with
  "Not ready" and "7 findings"
- **AND** "Review 4" is marked as the open one

#### Scenario: Details of the history
- **WHEN** a review of the commit `9f31c0e` came into the queue today at 10:42, and the reviews of the pull request have
  820,000 tokens together
- **THEN** its entry shows "Today, 10:42" and `9f31c0e`, and the history shows "820K tokens in all"

#### Scenario: Reviews without a verdict in the history
- **WHEN** a pull request has reviews that wait, run, failed and were cancelled, and one that is done with the note "Only
  the base branch was merged in"
- **THEN** they show "Waiting", "Running", "Failed", "Cancelled" and "Done", each with "No result"

#### Scenario: Unknown tokens in the history
- **WHEN** no review of the pull request has a number of tokens
- **THEN** the history shows no sum of tokens

#### Scenario: Pull request with one review
- **WHEN** a team lead opens the only review of a pull request
- **THEN** the page shows "1 review of this pull request" and "Review 1"

#### Scenario: Open an earlier review
- **WHEN** a team lead presses "Review 2" in the history of 4 reviews
- **THEN** the page of review 2 opens with its own findings and attempts, and "Review 2" is marked

#### Scenario: Earlier review says so
- **WHEN** a team lead opens a review that is not the last one of its pull request
- **THEN** the page shows "This is an earlier review." and the link "Open the last review", which opens the last one

#### Scenario: Last review has no notice
- **WHEN** a team lead opens the last review of a pull request
- **THEN** the page does not show "This is an earlier review."

#### Scenario: Link from before this version
- **WHEN** a team lead opens the saved address of a review
- **THEN** the page of this review opens

#### Scenario: Back to the list from an earlier review
- **WHEN** a team lead opens a review from a filtered list, then an earlier one in the history, and presses "Reviews"
- **THEN** the list has the same filters

### Requirement: The open pull requests can be filtered
The interface SHALL find the open pull requests by title or number and filter them by repository, author and state. The
choices are the repositories and authors of the open pull requests.

#### Scenario: Search the open pull requests
- **WHEN** a team lead enters `4818`, or a part of the title of #4818
- **THEN** the list shows #4818 and no pull request without this text

#### Scenario: Search the open pull requests by the number sign
- **WHEN** the numbers are 48, 481 and 1048 and a team lead enters `#48`
- **THEN** the list shows 48 and 481

#### Scenario: Filter the open pull requests
- **WHEN** a team lead chooses a repository, an author and the state "Not ready"
- **THEN** the list and its total hold only the pull requests that match all three

#### Scenario: States of the filter
- **WHEN** a team lead opens the filter "State"
- **THEN** it offers "All states", "Draft", "No review yet", "Ready" and "Not ready"
