# Verification Plan

## Scenario coverage

| Capability | Requirement | Scenario | Level | Critical | Test data / setup | Manual reason |
|---|---|---|---|---|---|---|
| installation | One command starts the product | First start | integration | yes | the real commands of the API, the worker and the scheduler as processes with embedded PostgreSQL and Redis; compose file as data; on a machine with Docker also the containers | — |
| installation | One command starts the product | Start of the server machine | unit | no | the real commands of the API, the worker and the scheduler as processes with embedded PostgreSQL and Redis; compose file as data; on a machine with Docker also the containers | — |
| installation | One command starts the product | Start of the server machine | manual | no | the installed product behind its proxy | cannot be automated: the check restarts the real server machine |
| installation | Wrong settings stop the start | Missing required setting | unit | no | environment without the setting; missing key file | — |
| installation | Wrong settings stop the start | Model refuses the token | integration | no | stub program `claude` that refuses the sign-in | — |
| installation | Wrong settings stop the start | Key file cannot be read | unit | no | environment without the setting; missing key file | — |
| installation | The product listens only locally | Request from another machine | unit | yes | compose file as data; signed event sent to the local port of a started server | — |
| installation | The product listens only locally | Request from another machine | manual | no | the installed product behind its proxy | cannot be automated: the check needs a second machine and the network of the real server |
| installation | The product listens only locally | Request through the proxy | integration | no | compose file as data; signed event sent to the local port of a started server | — |
| installation | An update keeps the data | Update | integration | yes | database of the first version with an account, a rule and a review; one more migration, and one that fails | — |
| installation | An update keeps the data | Change of the database fails | integration | yes | database of the first version with an account, a rule and a review; one more migration, and one that fails | — |
| installation | The health of the product can be checked | Everything works | integration | no | worker heartbeat of the scenario; database stopped | — |
| installation | The health of the product can be checked | Worker does not run | integration | no | worker heartbeat of the scenario; database stopped | — |
| installation | The health of the product can be checked | Database does not answer | integration | no | worker heartbeat of the scenario; database stopped | — |
| installation | An event is not lost in silence | Event while the database is off | integration | no | database connection that fails, then works; steered clock | — |
| pull-request-selection | A cancelled commit is left alone | Last commit was cancelled | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| pull-request-selection | A cancelled commit is left alone | New commit after the cancelling | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| pull-request-selection | A cancelled commit is left alone | Reopened pull request | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| pull-request-selection | A failed review is tried three times | Attempts are left | integration | no | stub GitHub of `tests/support.py`; saved state of earlier attempts | — |
| pull-request-selection | A failed review is tried three times | No attempts are left | integration | yes | stub GitHub of `tests/support.py`; saved state of earlier attempts | — |
| pull-request-selection | A failed review is tried three times | New commit after three failures | integration | no | stub GitHub of `tests/support.py`; saved state of earlier attempts | — |
| pull-request-selection | A failed review is tried three times | Repeat after three failures | integration | no | stub GitHub of `tests/support.py`; saved state of earlier attempts | — |
| repository-settings | A team lead turns a repository on or off | Turn a repository off | integration | yes | signed-in test client; own database with the rows of the scenario | — |
| repository-settings | A team lead turns a repository on or off | Turn a repository on | integration | no | signed-in test client; own database with the rows of the scenario | — |
| repository-settings | A team lead turns a repository on or off | Turn an unknown repository off | integration | no | signed-in test client; own database with the rows of the scenario | — |
| repository-settings | A team lead turns a repository on or off | Pull request opened while the repository was off | integration | no | signed-in test client; own database with the rows of the scenario | — |
| repository-settings | A team lead turns a repository on or off | Repository in the skip list of the server | integration | no | signed-in test client; own database with the rows of the scenario | — |
| repository-settings | The repositories are listed | List with a repository that is off | integration | no | signed-in test client; own database with the rows of the scenario; `skip_repos` in the server file | — |
| repository-settings | The repositories are listed | No repositories | integration | no | signed-in test client; own database with the rows of the scenario; `skip_repos` in the server file | — |
| repository-settings | A team lead sets the rules of one repository | Set a rule | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the rules of one repository | Remove a rule | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the rules of one repository | Value outside the limits | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the rules of one repository | Rules of an unknown repository | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the rules of one repository | Wrong expression | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the rules of one repository | Source of a value | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the common settings | Common setting | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the common settings | Common number outside the limits | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the common settings | Wrong model or effort | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the common settings | Wrong type of a common setting | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the common settings | Unknown setting | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | A team lead sets the common settings | Remove a common value | integration | no | signed-in test client; own database with the rows of the scenario; the settings file that the reviewer gets | — |
| repository-settings | Approval cannot be changed through the server | Change of an approval setting | integration | yes | signed-in test client; own database with the rows of the scenario | — |
| repository-settings | Approval cannot be changed through the server | Read the approval settings | integration | no | signed-in test client; own database with the rows of the scenario | — |
| repository-settings | The order of the settings is fixed | File against the common places | integration | no | each place of the settings with its own `language` | — |
| repository-settings | The order of the settings is fixed | Dashboard against the server settings | integration | no | each place of the settings with its own `language` | — |
| repository-settings | The order of the settings is fixed | Team lead against the file | integration | yes | each place of the settings with its own `language` | — |
| repository-settings | The order of the settings is fixed | Server settings for one repository | integration | no | each place of the settings with its own `language` | — |
| review-queue | Every review has one state | Successful review | integration | yes | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | Every review has one state | Attempt fails and attempts are left | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | Every review has one state | Last attempt fails | integration | yes | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | Every review has one state | Nothing to review again | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | Every review has one state | Requested review after a merge of the base branch | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | A pull request is in the queue once | Commit during the review | integration | yes | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | A pull request is in the queue once | Commit between two attempts | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | A pull request is in the queue once | Attempt fails after a new commit | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | The rules are checked again at the start | Pull request became a draft | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | The rules are checked again at the start | Requested pull request was closed | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | The rules are checked again at the start | Requested review keeps running | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | The order of the queue is fixed | Order of arrival | integration | yes | rows of waiting reviews; steered clock | — |
| review-queue | The order of the queue is fixed | Several pull requests from one run of the timer | integration | no | rows of waiting reviews; steered clock | — |
| review-queue | The order of the queue is fixed | Requested review goes first | integration | no | rows of waiting reviews; steered clock | — |
| review-queue | The order of the queue is fixed | Two requests | integration | no | rows of waiting reviews; steered clock | — |
| review-queue | The order of the queue is fixed | Request ends a pause | integration | no | rows of waiting reviews; steered clock | — |
| review-queue | The order of the queue is fixed | Quiet time does not hold others | integration | no | rows of waiting reviews; steered clock | — |
| review-queue | The number of running reviews is limited | All places are taken | integration | yes | rows of waiting reviews of several repositories | — |
| review-queue | The number of running reviews is limited | Two pull requests of one repository | integration | yes | rows of waiting reviews of several repositories | — |
| review-queue | The number of running reviews is limited | Limit is raised | integration | no | rows of waiting reviews of several repositories | — |
| review-queue | A team lead sees the queue | Queue with entries | integration | no | signed-in test client; own database with the rows of the scenario | — |
| review-queue | A team lead sees the queue | Empty queue | integration | no | signed-in test client; own database with the rows of the scenario | — |
| review-queue | A team lead asks for a review | Requested review of a skipped pull request | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead asks for a review | Already in the queue | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead asks for a review | Review runs already | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead asks for a review | Closed pull request | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead asks for a review | Unknown pull request | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead asks for a review | Unknown repository | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead asks for a review | Repository is off | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead cancels a review | Cancel a waiting review | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` that waits, so that the cancel comes at the chosen step | — |
| review-queue | A team lead cancels a review | Cancel a running review | integration | yes | signed-in test client; own database with the rows of the scenario; stub `bridge.py` that waits, so that the cancel comes at the chosen step | — |
| review-queue | A team lead cancels a review | Too late to cancel | integration | yes | signed-in test client; own database with the rows of the scenario; stub `bridge.py` that waits, so that the cancel comes at the chosen step | — |
| review-queue | A team lead cancels a review | Cancel a finished review | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` that waits, so that the cancel comes at the chosen step | — |
| review-queue | A team lead cancels a review | Cancel an unknown review | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` that waits, so that the cancel comes at the chosen step | — |
| review-queue | A team lead cancels a review | New commit after a cancelled review | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` that waits, so that the cancel comes at the chosen step | — |
| review-queue | A cancelled review leaves no pending status | Cancel between two attempts | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | A cancelled review leaves no pending status | Repository turned off between two attempts | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | A cancelled review leaves no pending status | Commit has a final status | integration | no | stub `bridge.py` that plays the scenario; own database; steered clock | — |
| review-queue | A team lead repeats a review | Repeat a failed review | integration | yes | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead repeats a review | Repeat a waiting review | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead repeats a review | Repeat for a closed pull request | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead repeats a review | Repeat an old review | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | A team lead repeats a review | Repeat an unknown review | integration | no | signed-in test client; own database with the rows of the scenario; stub `bridge.py` | — |
| review-queue | The queue survives a restart | Restart with waiting reviews | integration | no | worker process that is killed at the chosen step and started again | — |
| review-queue | The queue survives a restart | Restart during a review | integration | yes | worker process that is killed at the chosen step and started again | — |
| review-queue | The queue survives a restart | Restart during the last attempt | integration | yes | worker process that is killed at the chosen step and started again | — |
| review-queue | The queue survives a restart | Restart right after publishing | integration | yes | worker process that is killed at the chosen step and started again | — |
| review-records | One review can be read in full | Finished review | integration | yes | signed-in test client; own database with the rows of the scenario | — |
| review-records | One review can be read in full | Finding that was not confirmed | integration | no | signed-in test client; own database with the rows of the scenario | — |
| review-records | One review can be read in full | Failed review | integration | no | signed-in test client; own database with the rows of the scenario | — |
| review-records | One review can be read in full | Unknown review | integration | no | signed-in test client; own database with the rows of the scenario | — |
| review-records | The progress of a review is visible | Running review | integration | no | signed-in test client; own database with the rows of the scenario; steps of a stub `bridge.py` | — |
| review-records | The progress of a review is visible | Second attempt | integration | no | signed-in test client; own database with the rows of the scenario; steps of a stub `bridge.py` | — |
| review-records | The reviews are listed | Second page | integration | no | signed-in test client; own database with the rows of the scenario; 60 reviews in 2 repositories | — |
| review-records | The reviews are listed | Filter by repository | integration | no | signed-in test client; own database with the rows of the scenario; 60 reviews in 2 repositories | — |
| review-records | The reviews are listed | Nothing found | integration | no | signed-in test client; own database with the rows of the scenario; 60 reviews in 2 repositories | — |
| review-records | Statistics for a period | Totals | integration | yes | signed-in test client; own database with the rows of the scenario; reviews on both sides of the borders of the period | — |
| review-records | Statistics for a period | Times | integration | no | signed-in test client; own database with the rows of the scenario; reviews on both sides of the borders of the period | — |
| review-records | Statistics for a period | Border of the period | integration | no | signed-in test client; own database with the rows of the scenario; reviews on both sides of the borders of the period | — |
| review-records | Statistics for a period | Review that was not published | integration | no | signed-in test client; own database with the rows of the scenario; reviews on both sides of the borders of the period | — |
| review-records | Statistics for a period | Groups | integration | no | signed-in test client; own database with the rows of the scenario; reviews on both sides of the borders of the period | — |
| review-records | Statistics for a period | No data | integration | no | signed-in test client; own database with the rows of the scenario; reviews on both sides of the borders of the period | — |
| review-records | Statistics for a period | Wrong period | integration | no | signed-in test client; own database with the rows of the scenario; reviews on both sides of the borders of the period | — |
| review-records | Open pull requests are listed | States of open pull requests | integration | no | signed-in test client; own database with the rows of the scenario | — |
| review-records | Open pull requests are listed | Draft with a review | integration | no | signed-in test client; own database with the rows of the scenario | — |
| review-records | Open pull requests are listed | New commit after a review | integration | no | signed-in test client; own database with the rows of the scenario | — |
| review-records | Open pull requests are listed | Failed review after a published one | integration | no | signed-in test client; own database with the rows of the scenario | — |
| review-records | Open pull requests are listed | Only a failed review | integration | no | signed-in test client; own database with the rows of the scenario | — |
| review-records | The log is available | Only problems | integration | no | signed-in test client; own database with the rows of the scenario; 130 log entries | — |
| review-records | The log is available | Second page of the log | integration | no | signed-in test client; own database with the rows of the scenario; 130 log entries | — |
| review-records | The log is available | Action of a team lead | integration | no | signed-in test client; own database with the rows of the scenario; 130 log entries | — |
| review-records | Secrets are not shown | Token in an error | unit | yes | error text with the present token | — |
| review-records | Records are kept without a limit | Old review | integration | no | signed-in test client; own database with the rows of the scenario; a review of 400 days ago; the daily cleaning was run | — |
| review-records | Records are kept without a limit | Removed repository | integration | no | signed-in test client; own database with the rows of the scenario; a review of 400 days ago; the daily cleaning was run | — |
| review-status | A failed review gives an error status only at the end | First attempt fails | integration | no | stub GitHub and a stub reviewer that fails | — |
| review-status | A failed review gives an error status only at the end | Third attempt fails | integration | yes | stub GitHub and a stub reviewer that fails | — |
| review-status | A failed review gives an error status only at the end | Failure after a request | integration | no | stub GitHub and a stub reviewer that fails | — |
| review-triggers | Only genuine GitHub events are accepted | Correct signature | integration | yes | request with a body signed with the test secret | — |
| review-triggers | Only genuine GitHub events are accepted | Wrong signature | integration | yes | request with a body signed with the test secret | — |
| review-triggers | Only genuine GitHub events are accepted | No signature | integration | no | request with a body signed with the test secret | — |
| review-triggers | Only genuine GitHub events are accepted | Event of another kind | integration | no | request with a body signed with the test secret | — |
| review-triggers | An event puts the pull request into the queue | Opened pull request | integration | yes | signed event; stub `bridge.py select`; steered clock | — |
| review-triggers | An event puts the pull request into the queue | Skipped pull request in an event | integration | no | signed event; stub `bridge.py select`; steered clock | — |
| review-triggers | An event puts the pull request into the queue | Draft marked as ready in an event | integration | no | signed event; stub `bridge.py select`; steered clock | — |
| review-triggers | An event puts the pull request into the queue | New commit in an event | integration | no | signed event; stub `bridge.py select`; steered clock | — |
| review-triggers | An event puts the pull request into the queue | Second commit in the quiet time | integration | no | signed event; stub `bridge.py select`; steered clock | — |
| review-triggers | An event puts the pull request into the queue | Repeated delivery | integration | yes | signed event; stub `bridge.py select`; steered clock | — |
| review-triggers | An event puts the pull request into the queue | Repository is off | integration | no | signed event; stub `bridge.py select`; steered clock | — |
| review-triggers | A closed pull request leaves the queue | Closed while waiting | integration | no | signed event; row of a waiting or running review | — |
| review-triggers | A closed pull request leaves the queue | Closed while running | integration | no | signed event; row of a waiting or running review | — |
| review-triggers | A new repository is known at once | App installed on a repository | integration | no | signed installation event; steered clock | — |
| review-triggers | A new repository is known at once | Pull request older than the installation | integration | no | signed installation event; steered clock | — |
| review-triggers | A new repository is known at once | App removed from a repository | integration | no | signed installation event; steered clock | — |
| review-triggers | A new repository is known at once | App removed during a review | integration | no | signed installation event; steered clock | — |
| review-triggers | A timer finds what the events missed | Missed event | integration | yes | stub `bridge.py repos` and `select`; steered clock | — |
| review-triggers | A timer finds what the events missed | Pull request is already in the queue | integration | no | stub `bridge.py repos` and `select`; steered clock | — |
| review-triggers | A timer finds what the events missed | Missed closing | integration | no | stub `bridge.py repos` and `select`; steered clock | — |
| review-triggers | A timer finds what the events missed | One repository cannot be read | integration | no | stub `bridge.py repos` and `select`; steered clock | — |
| review-triggers | A timer finds what the events missed | Cancelled review is left alone | integration | no | stub `bridge.py repos` and `select`; steered clock | — |
| user-access | A team lead signs in with a login and a password | Correct password | integration | yes | account `anna`; blocked account | — |
| user-access | A team lead signs in with a login and a password | Letter case of the login | integration | no | account `anna`; blocked account | — |
| user-access | A team lead signs in with a login and a password | Wrong password | integration | yes | account `anna`; blocked account | — |
| user-access | A team lead signs in with a login and a password | Unknown login | integration | no | account `anna`; blocked account | — |
| user-access | A team lead signs in with a login and a password | Blocked account | integration | yes | account `anna`; blocked account | — |
| user-access | Guessing a password is slowed down | Eleventh try | integration | no | account `anna`; steered clock | — |
| user-access | Guessing a password is slowed down | After the pause | integration | no | account `anna`; steered clock | — |
| user-access | Guessing a password is slowed down | Login that does not exist | integration | no | account `anna`; steered clock | — |
| user-access | Everything needs a sign-in | Data without a session | integration | yes | test client without a session; every route of the server is tried | — |
| user-access | Everything needs a sign-in | Action without a session | integration | yes | test client without a session; every route of the server is tried | — |
| user-access | Another site cannot act for a team lead | Request from another site | integration | yes | signed-in client with a foreign `Origin` | — |
| user-access | A session ends | Sign-out | integration | no | signed-in client; steered clock | — |
| user-access | A session ends | Unused session | integration | no | signed-in client; steered clock | — |
| user-access | A session ends | Used session | integration | no | signed-in client; steered clock | — |
| user-access | The first account is made on the server | First account | integration | yes | the command as a process | — |
| user-access | The first account is made on the server | Login exists already | integration | no | the command as a process | — |
| user-access | The first account is made on the server | Short password in the command | integration | no | the command as a process | — |
| user-access | The first account is made on the server | No account yet | integration | no | the command as a process | — |
| user-access | Every team lead manages the accounts | Create an account | integration | no | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | Existing login | integration | no | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | Wrong login | integration | no | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | Short password | integration | no | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | Block an account | integration | yes | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | Block the own account | integration | no | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | New password for an account | integration | no | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | Short password in a reset | integration | no | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | Reset of the own password | integration | no | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | Unblock an account | integration | no | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | Unknown account | integration | no | two signed-in accounts | — |
| user-access | Every team lead manages the accounts | List of accounts | integration | no | two signed-in accounts | — |
| user-access | A team lead changes the own password | Correct present password | integration | no | account with two sessions | — |
| user-access | A team lead changes the own password | Wrong present password | integration | no | account with two sessions | — |
| user-access | A team lead changes the own password | New password is too short | integration | no | account with two sessions | — |

## Exclusions

| Capability | Scenario | Reason |
|---|---|---|
| — | — | None. |

## Requirement trace

| Capability | Requirement | Sources |
|---|---|---|
| installation | One command starts the product | [Q9] |
| installation | Wrong settings stop the start | [Q9] |
| installation | The product listens only locally | [Q9][Q20] |
| installation | An update keeps the data | [Q9] |
| installation | The health of the product can be checked | [Q9] |
| installation | An event is not lost in silence | [Q5] |
| pull-request-selection | A cancelled commit is left alone | [Q7] |
| pull-request-selection | A failed review is tried three times | [Q7] |
| repository-settings | A team lead turns a repository on or off | [Q7][Q13] |
| repository-settings | The repositories are listed | [Q7] |
| repository-settings | A team lead sets the rules of one repository | [Q7][Q21] |
| repository-settings | A team lead sets the common settings | [Q7] |
| repository-settings | Approval cannot be changed through the server | [Q8] |
| repository-settings | The order of the settings is fixed | [Q21] |
| review-queue | Every review has one state | [Q7] |
| review-queue | A pull request is in the queue once | [Q7] |
| review-queue | The rules are checked again at the start | [Q7] |
| review-queue | The order of the queue is fixed | [Q7] |
| review-queue | The number of running reviews is limited | [Q7] |
| review-queue | A team lead sees the queue | [Q7] |
| review-queue | A team lead asks for a review | [Q4][Q7][Q13] |
| review-queue | A team lead cancels a review | [Q7][Q13] |
| review-queue | A cancelled review leaves no pending status | [Q7] |
| review-queue | A team lead repeats a review | [Q7][Q13] |
| review-queue | The queue survives a restart | [Q7] |
| review-records | One review can be read in full | [Q7][Q14] |
| review-records | The progress of a review is visible | [Q7] |
| review-records | The reviews are listed | [Q7][Q14] |
| review-records | Statistics for a period | [Q14] |
| review-records | Open pull requests are listed | [Q14] |
| review-records | The log is available | [Q14] |
| review-records | Secrets are not shown | [Q8] |
| review-records | Records are kept without a limit | [Q22] |
| review-status | A failed review gives an error status only at the end | [Q7] |
| review-triggers | Only genuine GitHub events are accepted | [Q5] |
| review-triggers | An event puts the pull request into the queue | [Q5][Q6] |
| review-triggers | A closed pull request leaves the queue | [Q5][Q6] |
| review-triggers | A new repository is known at once | [Q5][Q6] |
| review-triggers | A timer finds what the events missed | [Q5] |
| user-access | A team lead signs in with a login and a password | [Q3] |
| user-access | Guessing a password is slowed down | [Q3] |
| user-access | Everything needs a sign-in | [Q3] |
| user-access | Another site cannot act for a team lead | [Q3] |
| user-access | A session ends | [Q3] |
| user-access | The first account is made on the server | [Q3][Q13] |
| user-access | Every team lead manages the accounts | [Q3][Q13] |
| user-access | A team lead changes the own password | [Q3] |

## Environment

- `uv` and `git`. The packages of the workspace bring PostgreSQL 16 and Redis 6.2 for the tests, so the tests need no
  Docker and no running service.
- Each test run creates its own database and removes it. No test uses a fixed port.
- GitHub and the model are always stubs. No test sends a request to the internet.
- The test of the containers for "First start" needs Docker. On a machine without Docker it is skipped, the test with
  processes still proves the scenario, and the apply report names the skipped test.
- Assumed without a question: the critical scenarios are those about access, lost or doubled reviews, the publishing on
  GitHub and the loss of data; the test data are built by the tests; the two scenarios about the real server machine
  get a manual check after the installation.
- Running application: no
