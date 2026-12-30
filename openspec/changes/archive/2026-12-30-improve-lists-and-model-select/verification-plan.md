# Verification Plan

## Scenario coverage

| Capability | Requirement | Scenario | Level | Critical | Test data / setup | Manual reason |
|---|---|---|---|---|---|---|
| list-controls | Lists have a search | Search over all pages | integration | yes | embedded PostgreSQL with reviews that the test writes; the page with a played server (MSW) | — |
| list-controls | Lists have a search | Search and filter together | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists have a search | Signs with a meaning in a search | integration | no | embedded PostgreSQL with reviews that the test writes; the page with a played server (MSW) | — |
| list-controls | Lists have a search | Only spaces | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists can be sorted | Sort by a number | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists can be sorted | Sort by a text | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists can be sorted | Sort over all pages | integration | yes | embedded PostgreSQL with reviews that the test writes; the page with a played server (MSW) | — |
| list-controls | Lists can be sorted | Entry without a value | integration | no | embedded PostgreSQL with reviews that the test writes; the page with a played server (MSW) | — |
| list-controls | Lists can be sorted | Row with the sum | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists can be sorted | Row with the sum on two pages | integration | no | the page with a played server (MSW) | — |
| list-controls | Each list has its columns to sort by | Columns of the other lists | integration | no | the page with a played server (MSW) | — |
| list-controls | Each list has its columns to sort by | Columns of the reviews | integration | no | the page with a played server (MSW) | — |
| list-controls | Each list has its columns to sort by | Sort the open pull requests | integration | no | the page with a played server (MSW) | — |
| list-controls | Each list has its columns to sort by | Sort by the age after another column | integration | no | the page with a played server (MSW) | — |
| list-controls | Each list has its columns to sort by | Sort the repositories | integration | no | the page with a played server (MSW) | — |
| list-controls | Each list has its columns to sort by | Sort the log | integration | no | the page with a played server (MSW) | — |
| list-controls | Each list has its columns to sort by | Sort the accounts | integration | no | the page with a played server (MSW) | — |
| list-controls | Each list has its columns to sort by | Sort the failed reviews | integration | no | the page with a played server (MSW) | — |
| list-controls | Each list has its columns to sort by | Sort the groups of the overview | integration | no | the page with a played server (MSW) | — |
| list-controls | Each list has its columns to sort by | Waiting reviews are not sorted | integration | no | the page with a played server (MSW) | — |
| list-controls | Sorting works on a phone | Sort on a phone | integration | no | the pages in Chromium, 390 pixels wide | — |
| list-controls | Sorting works on a phone | Sort another list on a phone | integration | no | the pages in Chromium, 390 pixels wide | — |
| list-controls | Lists have pages | List with two pages | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists have pages | List with one page | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists have pages | List of the waiting reviews with two pages | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists have pages | Pages of the repositories and accounts | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists have pages | Pages of the failed reviews | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists have pages | Pages of the groups | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists have pages | Change of the list opens page 1 | integration | no | the page with a played server (MSW) | — |
| list-controls | Lists have pages | Page exists no more | integration | no | the page with a played server (MSW) | — |
| list-controls | The view of a list is a part of the address | Reload of a changed list | integration | no | the page with a played server (MSW) | — |
| list-controls | The view of a list is a part of the address | Back from a review | integration | no | the page with a played server (MSW) | — |
| list-controls | The view of a list is a part of the address | Unknown sorting in the address | integration | no | the page with a played server (MSW) | — |
| list-controls | A search without a result offers a way back | Nothing matches | integration | no | the page with a played server (MSW) | — |
| list-controls | A search without a result offers a way back | Clear the search | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Filter the reviews | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Period with one day | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Filtered list is opened again | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Choices of the filters | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Next page of reviews | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Wrong period of reviews | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | No review matches | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Clear the filters of reviews | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | One row for a pull request | integration | yes | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Findings without an earlier number | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Row without a verdict | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Row after a merge of the base branch | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Open the last review | integration | no | the page with a played server (MSW) | — |
| review-pages | The page of a review shows the history of the pull request | History of a pull request | integration | yes | the page with a played server (MSW) | — |
| review-pages | The page of a review shows the history of the pull request | Details of the history | integration | no | the page with a played server (MSW) | — |
| review-pages | The page of a review shows the history of the pull request | Reviews without a verdict in the history | integration | no | the page with a played server (MSW) | — |
| review-pages | The page of a review shows the history of the pull request | Unknown tokens in the history | integration | no | the page with a played server (MSW) | — |
| review-pages | The page of a review shows the history of the pull request | Pull request with one review | integration | no | the page with a played server (MSW) | — |
| review-pages | The page of a review shows the history of the pull request | Open an earlier review | integration | no | the page with a played server (MSW) | — |
| review-pages | The page of a review shows the history of the pull request | Earlier review says so | integration | no | the page with a played server (MSW) | — |
| review-pages | The page of a review shows the history of the pull request | Last review has no notice | integration | no | the page with a played server (MSW) | — |
| review-pages | The page of a review shows the history of the pull request | Link from before this version | integration | no | the page with a played server (MSW) | — |
| review-pages | The page of a review shows the history of the pull request | Back to the list from an earlier review | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests can be filtered | Search the open pull requests | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests can be filtered | Search the open pull requests by the number sign | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests can be filtered | Filter the open pull requests | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests can be filtered | States of the filter | integration | no | the page with a played server (MSW) | — |
| review-records | The reviews are listed | Several reviews of one pull request | integration | yes | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The reviews are listed | First review of a pull request | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The reviews are listed | Cancelled review between two verdicts | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The reviews are listed | Last review has no verdict | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The reviews are listed | Only the base branch was merged in | integration | yes | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The reviews are listed | Unknown tokens in the sum | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The reviews are listed | State of the last review | integration | yes | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The reviews are listed | Period of the last review | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The reviews are listed | Second page | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The reviews are listed | Filter by repository | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The reviews are listed | Nothing found | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The log is available | Only problems | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The log is available | Second page of the log | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The log is available | Action of a team lead | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The log is available | Part of the text | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The log is available | Oldest entries first | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The list of reviews is searched and sorted by the server | Search by the number | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The list of reviews is searched and sorted by the server | Order by the pull request | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The list of reviews is searched and sorted by the server | Equal values | integration | yes | embedded PostgreSQL with reviews that the test writes | — |
| review-records | The list of reviews is searched and sorted by the server | Unknown column | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | A review names all reviews of its pull request | Reviews of the pull request | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| review-records | A review names all reviews of its pull request | Other pull requests are left out | integration | no | embedded PostgreSQL with reviews that the test writes | — |
| management-pages | The common settings are changed on a page | Save a common setting | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Save the text settings | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Choose the effort | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Remove a common setting | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Wrong common setting | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Wrong model on the page | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Approval on the page | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Choose the model | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Field for the exact name | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Exact name of a model | integration | yes | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Model that is not in the choice | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Back from another model | integration | no | the page with a played server (MSW) | — |
| management-pages | The repositories can be filtered | Search a repository | integration | no | the page with a played server (MSW) | — |
| management-pages | The repositories can be filtered | Repositories that are off | integration | no | the page with a played server (MSW) | — |
| management-pages | The log can be searched on the page | Search the log | integration | no | the page with a played server (MSW) | — |
| management-pages | The log can be searched on the page | Search the log without a result | integration | no | the page with a played server (MSW) | — |
| management-pages | The accounts can be filtered | Search an account | integration | no | the page with a played server (MSW) | — |
| management-pages | The accounts can be filtered | Blocked accounts | integration | no | the page with a played server (MSW) | — |

## Exclusions

| Capability | Scenario | Reason |
|---|---|---|
| — | — | None. |

## Requirement trace

| Capability | Requirement | Sources |
|---|---|---|
| list-controls | Lists have a search | [desc][Q2] |
| list-controls | Lists can be sorted | [desc][Q2] |
| list-controls | Each list has its columns to sort by | [desc][Q2] |
| list-controls | Sorting works on a phone | [desc][Q2] |
| list-controls | Lists have pages | [desc][Q2] |
| list-controls | The view of a list is a part of the address | [desc][Q2] |
| list-controls | A search without a result offers a way back | [desc][Q2] |
| review-pages | The list of reviews can be filtered | [desc][Q2][Q6] |
| review-pages | The page of a review shows the history of the pull request | [desc][Q2] |
| review-pages | The open pull requests can be filtered | [desc][Q2] |
| review-records | The reviews are listed | [desc][Q2][Q6][Q7] |
| review-records | The log is available | [desc][Q2] |
| review-records | The list of reviews is searched and sorted by the server | [desc][Q2] |
| review-records | A review names all reviews of its pull request | [desc][Q2] |
| management-pages | The common settings are changed on a page | [desc][Q3] |
| management-pages | The repositories can be filtered | [desc][Q2] |
| management-pages | The log can be searched on the page | [desc][Q2] |
| management-pages | The accounts can be filtered | [desc][Q2] |

## Environment

- The tests of the server need `uv` and `git`, the tests of the interface need Node.js 22 and npm. PostgreSQL and Redis
  come with the packages. GitHub and the model are always stubs.
- Test commands: `uv run pytest <file>` for Python and `npm --prefix apps/web test -- <file>` for TypeScript, with the
  file relative to `apps/web`.
- E2E: the real server on an empty test database, as the present tests in `e2e/` start it. The paths: the list with one
  row for a pull request, its history and the way back; the search and the sorting of the reviews over two pages; the
  exact name of a model.
- Assumed without a question: the critical scenarios are the grouping by pull request, the search and the sorting over
  all pages, and the saving of an exact model; the tests build their own data; no check stays manual.
- Running application: yes
