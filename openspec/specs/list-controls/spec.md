# list-controls Specification

## Purpose

Lets team leads find an entry in every list of the interface: the search, the sorting and the pages work in the same way
on all pages.

## Requirements

### Requirement: Lists have a search
The interface SHALL offer the field "Search" on the pages reviews, pull requests, repositories, accounts and log. It
finds the entries that hold the entered text in any letter case, over all pages of the list, without a button. Spaces at
the ends of the text do not count.

#### Scenario: Search over all pages
- **WHEN** a list has 60 entries, one on page 2 has the title "Round tax to two digits", and a team lead enters `round TAX`
  on page 1
- **THEN** the list shows only this entry and its total is 1

#### Scenario: Search and filter together
- **WHEN** a team lead chooses a repository and enters a text
- **THEN** the list holds only the entries that match both

#### Scenario: Signs with a meaning in a search
- **WHEN** a team lead enters `100%` and one title holds "100%" and another holds "100 times"
- **THEN** the list shows only the title with "100%"

#### Scenario: Only spaces
- **WHEN** a team lead enters only spaces
- **THEN** the list shows the same entries as with an empty field

### Requirement: Lists can be sorted
The interface SHALL sort a list by a column when a team lead presses its title. The first press sorts texts from A to Z
and numbers, ages and times with the largest or newest first. The next press turns the direction. The title of the column in
use shows the direction, also to a screen reader. The sorting covers all pages of the list.

#### Scenario: Sort by a number
- **WHEN** a team lead presses "Tokens" in the list of reviews once and then again
- **THEN** the pull request with the most tokens is the first one, and then the one with the fewest

#### Scenario: Sort by a text
- **WHEN** a team lead presses "Author" and the authors are `maria`, `Alex` and `boris`
- **THEN** the order is `Alex`, `boris`, `maria`

#### Scenario: Sort over all pages
- **WHEN** a list has 60 entries and the one with the most tokens is on page 2, and a team lead presses "Tokens" on page 1
- **THEN** this entry is the first one on page 1

#### Scenario: Entry without a value
- **WHEN** a team lead sorts by "Tokens" in either direction and one pull request has an unknown number of tokens
- **THEN** this pull request is the last one in both directions

#### Scenario: Row with the sum
- **WHEN** a team lead sorts the tokens by repository on the subscription page in either direction
- **THEN** the row "All" stays the last one

#### Scenario: Row with the sum on two pages
- **WHEN** 60 repositories have tokens and a team lead opens page 1 and then page 2 of the tokens by repository
- **THEN** both pages end with the row "All" with the sums of all 60 repositories, and the total of the list is 60

### Requirement: Each list has its columns to sort by
The interface SHALL offer the sorting only for the columns that the scenarios name. Before a press each list has its
first order, and the title of its column shows it.

#### Scenario: Columns of the other lists
- **WHEN** a team lead opens a page with a list
- **THEN** the open pull requests offer "Pull request", "Author" and "Age", with the oldest first
- **AND** the repositories offer "Repository", "State" and "Own rules", by the name first
- **AND** the log offers "Time", with the newest first
- **AND** the accounts offer "Login", "State" and "Last sign-in", by the login first
- **AND** the failed reviews of the queue offer "Pull request", "Attempts" and "Failed", with the newest first
- **AND** the repositories and authors of the overview offer every column, with the most reviews first
- **AND** the tokens by repository offer every column, with the most tokens first

#### Scenario: Columns of the reviews
- **WHEN** a team lead opens the reviews
- **THEN** the titles "Pull request", "Author", "Last review", "Findings", "Reviews" and "Tokens" can be pressed, and
  "State", "Verdict" and "Risk" cannot
- **AND** "Last review" shows that the newest one is the first

#### Scenario: Sort the open pull requests
- **WHEN** a team lead presses "Age" in the list of open pull requests, which shows the oldest first
- **THEN** the newest pull request is the first one

#### Scenario: Sort by the age after another column
- **WHEN** a team lead sorts the open pull requests by "Author" and then presses "Age" once
- **THEN** the oldest pull request is the first one

#### Scenario: Sort the repositories
- **WHEN** a team lead presses "Own rules" once and then again, and the repositories have 1, 3 and no own rules
- **THEN** the order is 3, 1 and none, and then none, 1 and 3, because no own rules count as 0

#### Scenario: Sort the log
- **WHEN** a team lead presses "Time" in the log, which shows the newest first
- **THEN** the oldest entry is the first one

#### Scenario: Sort the accounts
- **WHEN** a team lead presses "Last sign-in" and one account has never signed in
- **THEN** the account with the newest sign-in is the first one, and the one that never signed in is the last one

#### Scenario: Sort the failed reviews
- **WHEN** a team lead presses "Failed" at the failed reviews of the queue, which show the newest first
- **THEN** the review that failed first is the first one

#### Scenario: Sort the groups of the overview
- **WHEN** a team lead presses "Critical" in the table of the authors
- **THEN** the author with the most critical findings is the first one, and the table of the repositories keeps its order

#### Scenario: Waiting reviews are not sorted
- **WHEN** a team lead opens the queue with waiting reviews
- **THEN** no title of the waiting reviews can be pressed, and they stand in the order in which they start

### Requirement: Sorting works on a phone
The interface SHALL show, on a screen that is 390 pixels wide, the field "Sort by" with the columns of the list and a
button that turns the direction, in the place of the titles.

#### Scenario: Sort on a phone
- **WHEN** a team lead chooses "Tokens" in "Sort by" of the reviews on a phone and then presses the button for the direction
- **THEN** the pull request with the most tokens is the first one, and then the one with the fewest

#### Scenario: Sort another list on a phone
- **WHEN** a team lead opens a list that can be sorted on a phone
- **THEN** "Sort by" offers exactly the columns that the list offers on a wide screen and shows its first order

### Requirement: Lists have pages
The interface SHALL show 50 entries of a list on a page, and 100 of the log. The buttons "Previous" and "Next" and the
place in the list show only when there is more than one page. Each list on a page has its own pages.

#### Scenario: List with two pages
- **WHEN** 62 pull requests are open and a team lead presses "Next"
- **THEN** the list shows entries 51 to 62 and "51–62 of 62", "Next" cannot be pressed, and "Previous" leads back to
  "1–50 of 62"

#### Scenario: List with one page
- **WHEN** a list has 50 entries
- **THEN** it shows all of them, without "Previous" and "Next"

#### Scenario: List of the waiting reviews with two pages
- **WHEN** 55 reviews wait and a team lead presses "Next" at the waiting reviews
- **THEN** the list shows the places 51 to 55, and "Move to front" at the place 51 makes this review the first one

#### Scenario: Pages of the repositories and accounts
- **WHEN** there are 55 repositories, or 55 accounts, and a team lead presses "Next" on their page
- **THEN** the list shows 5 entries and "51–55 of 55"

#### Scenario: Pages of the failed reviews
- **WHEN** 55 reviews wait and 60 reviews failed in the last 7 days, and a team lead presses "Next" at the failed reviews
- **THEN** the failed reviews show "51–60 of 60" and the waiting reviews still show "1–50 of 55"

#### Scenario: Pages of the groups
- **WHEN** the overview has 55 authors and 3 repositories and a team lead presses "Next" at the authors
- **THEN** the authors show "51–55 of 55", and the repositories have no "Previous" and "Next"

#### Scenario: Change of the list opens page 1
- **WHEN** a team lead is on page 2 and changes the search, a filter or the sorting
- **THEN** the list shows page 1

#### Scenario: Page exists no more
- **WHEN** a team lead is on page 2 with one entry and this entry leaves the list
- **THEN** the list shows page 1

### Requirement: The view of a list is a part of the address
The interface SHALL keep the search, the filters, the sorting and the page of the lists of reviews, pull requests,
repositories, accounts and log in the address. The tables of the queue, the overview and the subscription begin with
their first order and page 1 each time the page opens.

#### Scenario: Reload of a changed list
- **WHEN** a team lead enters a text, sorts by "Tokens", opens page 2 of the reviews and loads the page again
- **THEN** the list has the same text, order and page

#### Scenario: Back from a review
- **WHEN** a team lead opens a review from a list with a search and a sorting, and presses "Reviews"
- **THEN** the list has the same search and sorting

#### Scenario: Unknown sorting in the address
- **WHEN** a team lead opens the reviews with a column in the address that does not exist
- **THEN** the list shows its first order

### Requirement: A search without a result offers a way back
The interface SHALL say that nothing matches when the search and the filters leave no entry, and offer to clear them.

#### Scenario: Nothing matches
- **WHEN** no open pull request, repository or account matches the search and the filters
- **THEN** the page shows "No pull requests found", "No repositories found" or "No accounts found", the text "Nothing
  matches the search and the filters." and the button "Clear filters"

#### Scenario: Clear the search
- **WHEN** a team lead presses "Clear filters"
- **THEN** the search and all filters are empty, the list shows all entries, and its sorting stays
