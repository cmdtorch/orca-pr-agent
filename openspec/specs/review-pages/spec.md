# review-pages Specification

## Purpose

Shows team leads what the bot reviewed, reviews now and will review next, and lets them ask for, move, cancel and repeat
reviews on the page.

## Requirements

### Requirement: The overview shows the statistics
The overview SHALL show the numbers of the published reviews of a period, the reviews per day, the findings by severity
and category, and tables by repository and author. It opens with the last 7 days of all repositories.

#### Scenario: Numbers of the period
- **WHEN** 96 reviews of 61 pull requests were published in the last 7 days, 36 of them ready, with 148 findings, 9 of
  them critical
- **THEN** the overview shows 96 reviews "of 61 pull requests", 148 findings "9 of them critical" and "38%" with "36 of
  96 reviews are ready"
- **AND** it shows the medians to the first review, to the merge and of the review duration, and "—" for a median without
  data

#### Scenario: Another period
- **WHEN** a team lead chooses "30 days"
- **THEN** all numbers, charts and tables are of the last 30 days, today included
- **AND** the other choices are "7 days", "90 days" and "1 year"

#### Scenario: One repository
- **WHEN** a team lead chooses one repository
- **THEN** all numbers, charts and tables are only of this repository

#### Scenario: Weekly limit on the overview
- **WHEN** 63% of the weekly limit is used and a team lead presses the link "Resets Thu 31 Dec at 09:00" under it
- **THEN** the section Subscription opens

#### Scenario: Weekly limit is unknown
- **WHEN** the bot has no limit data yet
- **THEN** the weekly limit shows "—" with a link "No data yet" to the section Subscription

#### Scenario: Weekly limit after the reset
- **WHEN** the weekly reset time has passed since the last report
- **THEN** the weekly limit shows "0%" and the link "New data comes with the next review"

#### Scenario: Overview without reviews
- **WHEN** no review was published in the period
- **THEN** the overview shows "No reviews in this period" and "Published reviews show up here. Choose a longer period or
  another repository.", and the filters stay available

### Requirement: The queue shows running reviews with their steps
The queue SHALL show for each running review its pull request, its steps with their times, its attempt and how long the
attempt runs. It also shows how many places are in use. The queue refreshes every 5 seconds.

#### Scenario: Running review in the queue
- **WHEN** a review runs, its first attempt started at 11:58 and its last step is "reviewer asked" at 11:59
- **THEN** the steps Queued, Started, Code ready and Reviewer asked have their times, Reviewer answered shows "now" and
  Published shows "—"
- **AND** the card shows "Attempt 1 of 3" and the time since 11:58

#### Scenario: Places in use
- **WHEN** 2 reviews run and `max_parallel` is 3
- **THEN** the queue shows "2 of 3 places in use"

#### Scenario: Queue changes by itself
- **WHEN** a review is published while the queue is on the screen
- **THEN** it leaves the running reviews within 10 seconds without an action of the team lead

#### Scenario: Open a review from the queue
- **WHEN** a team lead presses the pull request of a review in the queue
- **THEN** the page of this review opens

### Requirement: The queue shows why a review waits
The queue SHALL list the waiting reviews by their place in the queue. A review in a pause keeps its place, also when a
later one starts first. Each one shows its place, when it starts, its attempts, when it came in, and who asked for it.
When several reasons to wait apply, the first of these shows: the used-up limit, the pause, the running review of the
repository, the free place.

#### Scenario: Reasons to wait
- **WHEN** four reviews wait: one needs only a free place, one is of a repository with a running review, one waits until
  12:07 after a failed attempt and one has its quiet time until 12:05
- **THEN** they show "When a place is free", "After the running review of this repository", "Next attempt at 12:07" and
  "Quiet time until 12:05"

#### Scenario: Two reasons to wait
- **WHEN** a review has its quiet time until 12:05 and another review of its repository runs
- **THEN** it shows "Quiet time until 12:05", and after 12:05 "After the running review of this repository"

#### Scenario: Failed attempt of a waiting review
- **WHEN** a waiting review has one failed attempt with the error "The model did not answer"
- **THEN** it shows "1 of 3" and this error

#### Scenario: Requested review in the queue
- **WHEN** the team lead `anna` asked for a waiting review
- **THEN** it shows "Requested by anna"

#### Scenario: Empty queue on the page
- **WHEN** no review runs, waits or failed in the last 7 days
- **THEN** the page shows "The queue is empty", "No review runs, waits or failed in the last 7 days." and the button
  "Request a review"

### Requirement: The queue shows failed reviews
The queue SHALL list the reviews that failed in the last 7 days, the newest first, with the error, the attempts and the
time of the failure.

#### Scenario: Open a failed review
- **WHEN** a team lead presses "Open" at a failed review
- **THEN** the page of this review opens

#### Scenario: Repeat from the queue
- **WHEN** a team lead presses "Repeat" at a failed review
- **THEN** the waiting reviews show a new review of this pull request with "0 of 3" attempts

### Requirement: A team lead asks for a review on the page
The interface SHALL offer a dialog "Request a review" with a repository that is on and the number of a pull request. A
refused request keeps the dialog open.

#### Scenario: Request in the dialog
- **WHEN** a team lead chooses a repository, enters the number of an open pull request and presses "Request"
- **THEN** the dialog closes and the waiting reviews show this pull request with "Requested by" and the login

#### Scenario: Refused request in the dialog
- **WHEN** a team lead requests a review of a closed pull request
- **THEN** the dialog stays open with both values and shows "The pull request is not open"

#### Scenario: Pull request does not exist
- **WHEN** a team lead requests a review of a number that is not a pull request of the repository
- **THEN** the dialog stays open with both values and shows "The pull request does not exist"

#### Scenario: Number is missing
- **WHEN** a team lead presses "Request" with an empty number or a text that is not a whole number above 0
- **THEN** the number field shows "Enter the number of the pull request" and no request is sent

#### Scenario: Close the request dialog
- **WHEN** a team lead presses "Close" in the dialog
- **THEN** the dialog closes and no review is requested

### Requirement: A team lead moves a review to the front
The server SHALL put a waiting review before all other waiting reviews when a team lead moves it to the front, also
before reviews that were asked for earlier. The review then counts as asked for by this team lead, and the rest of its
quiet time or pause ends.

#### Scenario: Move a review to the front
- **WHEN** three reviews wait, a team lead asked for the first one, and another team lead presses "Move to front" at the
  third one
- **THEN** the third review has place 1 and shows "Requested by" with the login of the second team lead
- **AND** its count of attempts stays the same

#### Scenario: Move a review that started
- **WHEN** a team lead presses "Move to front" at a review that has just started
- **THEN** the page shows "The review does not wait" and the review runs on

#### Scenario: Move an unknown review
- **WHEN** a request asks to move a review that does not exist
- **THEN** the answer is 404 with the text "The review does not exist"

### Requirement: A team lead cancels a review on the page
The interface SHALL ask "Cancel this review?" before it cancels a waiting or running review. The question names the
repository and the pull request.

#### Scenario: Cancel a waiting review on the page
- **WHEN** a team lead presses "Cancel" at a waiting review and then "Cancel review"
- **THEN** the review leaves the queue
- **AND** the question said "acme/core-billing #4825 waits for its review. The bot publishes nothing."

#### Scenario: Cancel a running review on the page
- **WHEN** a team lead presses "Cancel" at a running review and then "Cancel review"
- **THEN** its button becomes "Stopping" and cannot be pressed, until the review leaves the queue
- **AND** the question said "acme/core-billing #4821 is under review. The bot stops and publishes nothing."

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

### Requirement: One review has a page
The interface SHALL show one review with its state, verdict, risk, summary, author, commit, duration, model, tokens,
findings and all attempts with their steps, times and errors. A review that waits or runs refreshes every 5 seconds.

#### Scenario: Review that is done
- **WHEN** a team lead opens a review with 3 findings that was published by its second attempt
- **THEN** the page shows the verdict, the summary, each finding with severity, category, confidence, file and line, and
  both attempts, the first one with its error
- **AND** "Open on GitHub" leads to the review on GitHub and "Reviews" leads back to the list

#### Scenario: Finding that is not confirmed
- **WHEN** a finding was not confirmed
- **THEN** it shows the mark "Not confirmed"

#### Scenario: Review that failed
- **WHEN** a team lead opens a failed review
- **THEN** the page shows "No review was published." and each attempt with its last step and its error
- **AND** "Open on GitHub" leads to the pull request

#### Scenario: Review that was cancelled
- **WHEN** a team lead opens a review that `anna` cancelled, or one that the bot cancelled because of a newer commit
- **THEN** the page shows "Cancelled by anna", or "A newer commit came"

#### Scenario: Review with a note
- **WHEN** a team lead opens a review that is done with the note "Only the base branch was merged in"
- **THEN** the page shows this note and no verdict

#### Scenario: Repeat from the page of a review
- **WHEN** a team lead presses "Repeat" on the page of a finished review
- **THEN** the queue opens and shows the new waiting review

#### Scenario: Review that is not finished
- **WHEN** a team lead opens a review that waits or runs
- **THEN** the page has no button "Repeat" and shows the steps that are done

#### Scenario: Review does not exist
- **WHEN** a team lead opens the address of a review that does not exist
- **THEN** the page shows "The review does not exist" and a link to the list of reviews

### Requirement: The open pull requests are shown
The interface SHALL list the open pull requests of the repositories that are on, the oldest first, with author, age and
state. A team lead can ask for a review of each one.

#### Scenario: States on the page
- **WHEN** the open pull requests are a draft, one without a review, a ready one and a not ready one
- **THEN** they show "Draft", "No review yet", "Ready" and "Not ready"

#### Scenario: New commit since the review
- **WHEN** a ready pull request got a new commit that is not reviewed
- **THEN** it shows "Ready" and "The last commit is not reviewed"

#### Scenario: Links of a pull request
- **WHEN** a pull request has a published review
- **THEN** its name opens the page of the last published review, and "GitHub" opens the pull request on GitHub

#### Scenario: Pull request without a published review
- **WHEN** a pull request has no published review
- **THEN** its name opens the pull request on GitHub

#### Scenario: Request from the list
- **WHEN** a team lead presses "Request a review" at a pull request
- **THEN** its button becomes "In the queue" and cannot be pressed

#### Scenario: Pull request is in the queue already
- **WHEN** a team lead opens the list and a review of a pull request waits or runs
- **THEN** its button is "In the queue" and cannot be pressed

#### Scenario: No open pull request
- **WHEN** no pull request is open
- **THEN** the page shows "No open pull requests" and "Open pull requests of the repositories that are on show up here."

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
