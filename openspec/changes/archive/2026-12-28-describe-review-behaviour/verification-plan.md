# Verification Plan

## Scenario coverage

| Capability | Requirement | Scenario | Level | Critical | Test data / setup | Manual reason |
|---|---|---|---|---|---|---|
| pull-request-selection | New pull requests are reviewed | New pull request | integration | yes | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | New pull requests are reviewed | Several new pull requests | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Drafts are skipped | Draft pull request | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Drafts are skipped | Draft becomes ready | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Drafts are skipped | Drafts allowed | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Skip rules by title, branch, label and author | Work in progress title | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Skip rules by title, branch, label and author | Skip label | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Skip rules by title, branch, label and author | Bot author | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Skip rules by title, branch, label and author | Listed author | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Skip rules by title, branch, label and author | Base branch pattern | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Skip rules by title, branch, label and author | Head branch pattern | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Skip rules by title, branch, label and author | Wrong pattern | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Old pull requests are left alone | Opened before the repository was found | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Old pull requests are left alone | Opened after the repository was found | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Old pull requests are left alone | Old pull request with a review | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | Old pull requests are left alone | Number limit | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | New commits get one new review | No new commit | integration | yes | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | New commits get one new review | Quiet time is not over | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | New commits get one new review | Quiet time is over | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | New commits get one new review | Another commit in the quiet time | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | A failed review is tried three times | Attempts are left | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | A failed review is tried three times | No attempts are left | integration | yes | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | A failed review is tried three times | New commit after three failures | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| pull-request-selection | A requested review ignores the skip rules | Requested review of a draft | integration | no | stub GitHub with the open pull requests of the scenario; saved state of earlier reviews | — |
| review-status | The status shows the verdict | Review in progress | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | The status shows the verdict | Ready pull request | integration | yes | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | The status shows the verdict | Pull request with findings | integration | yes | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | The status shows the verdict | Not ready with no findings | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | Facts can only lower the verdict | Ready with a finding | integration | yes | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | Facts can only lower the verdict | Diff not read in full | integration | yes | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | Facts can only lower the verdict | High risk | integration | yes | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | Facts can only lower the verdict | Finding below the confidence limit | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | A person must approve some clean pull requests | Sensitive area | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | A person must approve some clean pull requests | Large pull request | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | A person must approve some clean pull requests | Pull request at the line limit | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | A person must approve some clean pull requests | Failed check | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | A person must approve some clean pull requests | Checks do not finish | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | A person must approve some clean pull requests | Checks cannot be read | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | A person must approve some clean pull requests | Own status is not a check | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | A failed review gives an error status only at the end | First attempt fails | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | A failed review gives an error status only at the end | Third attempt fails | integration | yes | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | No status without a real review | Dry run | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | No status without a real review | Status switched off | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| review-status | No status without a real review | Skipped pull request | integration | no | local git repository with one pull request; stub GitHub; stub reviewer with the answer of the scenario | — |
| repeat-review | The reviewer sees the history | Repeat review | integration | no | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | The reviewer sees the history | First review | integration | no | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | The reviewer sees the history | Discussion | integration | no | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | A closed discussion names who closed it | Closed discussion | integration | no | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | A closed discussion names who closed it | Open discussion | integration | no | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | A closed discussion names who closed it | Closed discussions cannot be read | integration | no | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | Earlier findings count in the verdict | Earlier finding is still open | integration | yes | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | Earlier findings count in the verdict | Earlier findings are settled | integration | no | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | A merge of the base branch needs no new review | Only the base branch was merged in | integration | yes | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | A merge of the base branch needs no new review | Review of an unchanged pull request on request | integration | no | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | A stopped run publishes no second review | Bot stopped after publishing | integration | yes | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repeat-review | An approval is taken back | Problem after an approval | integration | yes | local git repository; first review saved, then the new commit; stub GitHub and stub reviewer | — |
| repository-settings | A repository sets a fixed list of settings | Accepted settings | integration | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | A repository sets a fixed list of settings | Settings of the server | unit | yes | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | A repository sets a fixed list of settings | Another repository in the file | unit | yes | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | Values of a wrong type are ignored | Wrong types | unit | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | Values of a wrong type are ignored | File is not an object | unit | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | Numbers stay within limits | Numbers above the limits | unit | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | Numbers stay within limits | Numbers below the limits | unit | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | The order of the settings is fixed | File against the common places | integration | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | The order of the settings is fixed | Dashboard against the server settings | integration | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | The order of the settings is fixed | Server settings for one repository | integration | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | The file comes from the default branch | Pull request changes the file | integration | yes | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | The file is read again every 15 minutes | Changed file within 15 minutes | integration | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | The file is read again every 15 minutes | Changed file after 15 minutes | integration | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | The file is read again every 15 minutes | Deleted file | integration | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | The file is read again every 15 minutes | GitHub does not answer | integration | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |
| repository-settings | The file is read again every 15 minutes | File is not JSON | integration | no | `.pr-review.json` on the default branch of the stub GitHub; settings files and database of the test folder | — |

## Exclusions

| Capability | Scenario | Reason |
|---|---|---|
| — | — | None. |

## Requirement trace

| Capability | Requirement | Sources |
|---|---|---|
| pull-request-selection | New pull requests are reviewed | [desc] |
| pull-request-selection | Drafts are skipped | [desc] |
| pull-request-selection | Skip rules by title, branch, label and author | [desc] |
| pull-request-selection | Old pull requests are left alone | [desc] |
| pull-request-selection | New commits get one new review | [desc] |
| pull-request-selection | A failed review is tried three times | [desc] |
| pull-request-selection | A requested review ignores the skip rules | [desc] |
| review-status | The status shows the verdict | [desc] |
| review-status | Facts can only lower the verdict | [desc] |
| review-status | A person must approve some clean pull requests | [desc] |
| review-status | A failed review gives an error status only at the end | [desc] |
| review-status | No status without a real review | [desc] |
| repeat-review | The reviewer sees the history | [desc] |
| repeat-review | A closed discussion names who closed it | [desc] |
| repeat-review | Earlier findings count in the verdict | [desc] |
| repeat-review | A merge of the base branch needs no new review | [desc] |
| repeat-review | A stopped run publishes no second review | [desc] |
| repeat-review | An approval is taken back | [desc] |
| repository-settings | A repository sets a fixed list of settings | [desc] |
| repository-settings | Values of a wrong type are ignored | [desc] |
| repository-settings | Numbers stay within limits | [desc] |
| repository-settings | The order of the settings is fixed | [desc] |
| repository-settings | The file comes from the default branch | [desc] |
| repository-settings | The file is read again every 15 minutes | [desc] |

## Environment

- `python3` (3.10 or newer, with `sqlite3`) and `git`. No network, no GitHub account, no Claude sign-in.
- Each test uses its own temporary folder with a copy of the bot. The settings, the data and the database of the
  server are never read or written.
- Real parts: the bot's code, `git`, SQLite. Stubs: GitHub (the `gh` command) and the reviewer (the `claude` command).
- The behaviour exists already, so a new test passes at once. Each group proves its tests in another way: it breaks the
  rule in a copy of the bot and sees the test fail.
- Assumed without a question: the level and the critical mark of each scenario, `unittest` as the test tool.
- Running application: no
