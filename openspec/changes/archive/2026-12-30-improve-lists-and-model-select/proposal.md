# Proposal

## Why

The list of reviews has one row for each review, so a pull request with several reviews fills several rows and its
history is hard to follow. The lists of the interface also lack search, sorting and, on most pages, pages, and the model
is a free text that a team lead must know by heart. [desc]

## What Changes

- The page "Reviews" shows one row for each pull request with the data of its last review, the findings of the previous
  and the last review, the number of reviews and the sum of their tokens. The filters by state and period apply to the
  last review. [desc][Q2][U1]
- **BREAKING** for programs that use the API: the data behind this page is grouped by pull request. [desc]
- The page of a review shows all reviews of its pull request and opens each of them. An earlier review says so and leads
  to the last one. The addresses of reviews stay as they are. [desc][Q2][U2][U3]
- Reviews, pull requests, repositories, accounts and the log get a search. Pull requests, repositories and accounts also
  get filters. [desc][Q2][U4][U5][U6][U7]
- The lists can be sorted by their columns, on a phone with a field and a button for the direction. The waiting reviews
  of the queue keep the order in which they start. [desc][Q2][U9][U10][U11][U13]
- Every list has pages. The buttons for the pages show only when the list has more than one page. [desc][Q2]
- The setting "Model" is a choice of `opus`, `sonnet`, `haiku` and `fable`. "Other" opens a field for the exact name of
  a model. [desc][Q3][U8]
- End-to-end tests in a browser run against the real server with an empty test database. [Q5]

### Out of scope

- Everything that is not about the lists or the choice of the model. [Q4]

## Capabilities

### New Capabilities

- `list-controls`: the search, the sorting and the pages that the lists of the interface have in common. [desc][Q2]

### Modified Capabilities

- `review-pages`: the list of reviews has one row for each pull request, the page of a review has the history, and the
  open pull requests get a search and filters. [desc][Q2]
- `review-records`: the server lists the reviewed pull requests with their last review, and gives the reviews of one pull
  request. [desc][Q2]
- `management-pages`: repositories, log and accounts get a search, repositories and accounts get filters, and the model
  is a choice. [desc][Q2][Q3]

## Impact

- `apps/web/`: the shared table, pager and filters, and every page with a list. [desc][Q2]
- `apps/api/`: the calls that give the reviews, one review and the log. The database has the link from a review to its
  pull request already. [desc]
- `auto-review/`: no change, because the reviewer takes any valid name of a model already. [Q3]
- `e2e/`: tests of the new paths, and the tests and screens that use the list of reviews. [Q5]

## Assumptions & Open Questions

- "Previous findings" are the ones of the last earlier review of the pull request that has a verdict. Without such a
  review only the present number shows. [assumption]
- A list has 50 entries on a page, and the log keeps its 100. [assumption]
- The search finds a part of the text in any letter case: the title or the number of a pull request, the name of a
  repository, the login of an account, the text of a log entry. [assumption]
- Search, sorting and filters cover the whole list, not only the page on the screen. A change of one of them opens
  page 1. [assumption]
- The search, the sorting, the filters and the page are a part of the address, as the filters are now. On a page with
  several tables this holds only for the filters. [assumption]
- The first order of every list stays as it is now, but the tokens by repository begin with the most tokens, as on the
  approved screen. An entry without a value, for example with unknown tokens, comes last
  in both directions. [assumption]
- The row "All" of the tokens stays the last one in every order and on every page. [assumption]
- No own rules of a repository count as 0 in the sorting. [assumption]
- A review without a verdict shows its state and "No result" in the history, also when only the base branch was merged
  in. [assumption]
- A model that is in use and is not in the choice, for example from the server file, shows as "Other" with its name.
  [assumption]
- The risk stays a column of the list of reviews. [assumption]
- The first press on the title of a column sorts texts from A to Z and numbers and times with the largest or newest
  first. [assumption]
- The search of a pull request compares with `#` and the number, so `#48` finds the numbers that begin with 48.
  [assumption]
- The history of a pull request shows all its reviews, without pages. [assumption]
- A last review that waits, runs, failed or was cancelled shows "—" as verdict, risk and findings. [assumption]
- The choice "Off" of the repositories holds the ones that the server file turned off too. [assumption]
