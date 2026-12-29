# Verification Plan

## Scenario coverage

| Capability | Requirement | Scenario | Level | Critical | Test data / setup | Manual reason |
|---|---|---|---|---|---|---|
| web-app | A team lead signs in on a page | Sign-in on the page | integration | yes | the page with a played server (MSW) | — |
| web-app | A team lead signs in on a page | Wrong password on the page | integration | no | the page with a played server (MSW) | — |
| web-app | A team lead signs in on a page | Too many attempts on the page | integration | no | the page with a played server (MSW) | — |
| web-app | A team lead signs in on a page | Empty password | integration | no | the page with a played server (MSW) | — |
| web-app | Every section needs a session | Link without a session | integration | yes | the page with a played server (MSW) | — |
| web-app | Every section needs a session | Session ends during the work | integration | yes | the page with a played server (MSW) | — |
| web-app | Every section needs a session | Open page keeps the session | integration | no | the page with a played server (MSW) | — |
| web-app | Every section needs a session | Sign-out on the page | integration | no | the page with a played server (MSW) | — |
| web-app | The navigation leads to nine sections | Open a section | integration | no | the page with a played server (MSW) | — |
| web-app | The navigation leads to nine sections | Reload of a page | integration | no | the page with a played server (MSW) | — |
| web-app | The navigation leads to nine sections | Unknown address | integration | no | the page with a played server (MSW) | — |
| web-app | Every page shows the state of the bot | Reviews wait | integration | no | the page with a played server (MSW) | — |
| web-app | Every page shows the state of the bot | No review waits | integration | no | the page with a played server (MSW) | — |
| web-app | Every page shows the state of the bot | Worker is online | integration | no | the page with a played server (MSW) | — |
| web-app | Every page shows the state of the bot | Worker is offline | integration | no | the page with a played server (MSW) | — |
| web-app | Every page shows the state of the bot | Worker never started | integration | no | the page with a played server (MSW) | — |
| web-app | The interface has a dark and a light theme | First visit | integration | no | the page with a played server (MSW), the theme of the device set by the test | — |
| web-app | The interface has a dark and a light theme | Change of the theme | integration | no | the page with a played server (MSW), the theme of the device set by the test | — |
| web-app | The interface has a dark and a light theme | Theme after a reload | integration | no | the page with a played server (MSW), the theme of the device set by the test | — |
| web-app | Every section works on a phone | Navigation on a phone | integration | no | the built pages in a browser that is 390 pixels wide | — |
| web-app | Every section works on a phone | Table on a phone | integration | no | the built pages in a browser that is 390 pixels wide | — |
| web-app | Loading is visible | Section loads | integration | no | the page with a played server (MSW) | — |
| web-app | An error offers a new try | Data does not load | integration | yes | the page with a played server (MSW) | — |
| web-app | An error offers a new try | Error text of the server | integration | no | the page with a played server (MSW) | — |
| web-app | An error offers a new try | Try again | integration | no | the page with a played server (MSW) | — |
| web-app | An error offers a new try | Refresh fails | integration | no | the page with a played server (MSW) | — |
| web-app | A refused action says why | Action is refused | integration | no | the page with a played server (MSW) | — |
| web-app | A refused action says why | Action without an answer | integration | no | the page with a played server (MSW) | — |
| web-app | A refused action says why | Two presses | integration | no | the page with a played server (MSW) | — |
| web-app | Three actions ask for a confirmation | Confirmation is refused | integration | no | the page with a played server (MSW) | — |
| web-app | Times are in UTC | Days of a time | unit | no | fixed times and the time zone UTC+4 | — |
| web-app | Times are in UTC | Times with seconds | unit | no | fixed times and the time zone UTC+4 | — |
| web-app | Times are in UTC | Time ago | unit | no | fixed times and the time zone UTC+4 | — |
| web-app | Times are in UTC | Time of a reset | unit | no | fixed times and the time zone UTC+4 | — |
| web-app | Times are in UTC | Device in another time zone | unit | no | fixed times and the time zone UTC+4 | — |
| user-access | Everything needs a sign-in | Interface without a session | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock, a folder with built files | — |
| user-access | Everything needs a sign-in | Unknown address of the API | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock, a folder with built files | — |
| review-pages | The overview shows the statistics | Numbers of the period | integration | no | the page with a played server (MSW) | — |
| review-pages | The overview shows the statistics | Another period | integration | no | the page with a played server (MSW) | — |
| review-pages | The overview shows the statistics | One repository | integration | no | the page with a played server (MSW) | — |
| review-pages | The overview shows the statistics | Weekly limit on the overview | integration | no | the page with a played server (MSW) | — |
| review-pages | The overview shows the statistics | Weekly limit is unknown | integration | no | the page with a played server (MSW) | — |
| review-pages | The overview shows the statistics | Weekly limit after the reset | integration | no | the page with a played server (MSW) | — |
| review-pages | The overview shows the statistics | Overview without reviews | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows running reviews with their steps | Running review in the queue | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows running reviews with their steps | Places in use | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows running reviews with their steps | Queue changes by itself | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows running reviews with their steps | Open a review from the queue | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows why a review waits | Reasons to wait | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows why a review waits | Two reasons to wait | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows why a review waits | Failed attempt of a waiting review | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows why a review waits | Requested review in the queue | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows why a review waits | Empty queue on the page | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows failed reviews | Open a failed review | integration | no | the page with a played server (MSW) | — |
| review-pages | The queue shows failed reviews | Repeat from the queue | integration | no | the page with a played server (MSW) | — |
| review-pages | A team lead asks for a review on the page | Request in the dialog | integration | yes | the page with a played server (MSW) | — |
| review-pages | A team lead asks for a review on the page | Refused request in the dialog | integration | no | the page with a played server (MSW) | — |
| review-pages | A team lead asks for a review on the page | Pull request does not exist | integration | no | the page with a played server (MSW) | — |
| review-pages | A team lead asks for a review on the page | Number is missing | integration | no | the page with a played server (MSW) | — |
| review-pages | A team lead asks for a review on the page | Close the request dialog | integration | no | the page with a played server (MSW) | — |
| review-pages | A team lead moves a review to the front | Move a review to the front | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock; the page with a played server (MSW) | — |
| review-pages | A team lead moves a review to the front | Move a review that started | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock; the page with a played server (MSW) | — |
| review-pages | A team lead moves a review to the front | Move an unknown review | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock; the page with a played server (MSW) | — |
| review-pages | A team lead cancels a review on the page | Cancel a waiting review on the page | integration | no | the page with a played server (MSW) | — |
| review-pages | A team lead cancels a review on the page | Cancel a running review on the page | integration | yes | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Filter the reviews | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Period with one day | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Filtered list is opened again | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Choices of the filters | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Next page of reviews | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Wrong period of reviews | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | No review matches | integration | no | the page with a played server (MSW) | — |
| review-pages | The list of reviews can be filtered | Clear the filters of reviews | integration | no | the page with a played server (MSW) | — |
| review-pages | One review has a page | Review that is done | integration | no | the page with a played server (MSW) | — |
| review-pages | One review has a page | Finding that is not confirmed | integration | no | the page with a played server (MSW) | — |
| review-pages | One review has a page | Review that failed | integration | no | the page with a played server (MSW) | — |
| review-pages | One review has a page | Review that was cancelled | integration | no | the page with a played server (MSW) | — |
| review-pages | One review has a page | Review with a note | integration | no | the page with a played server (MSW) | — |
| review-pages | One review has a page | Repeat from the page of a review | integration | no | the page with a played server (MSW) | — |
| review-pages | One review has a page | Review that is not finished | integration | no | the page with a played server (MSW) | — |
| review-pages | One review has a page | Review does not exist | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests are shown | States on the page | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests are shown | New commit since the review | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests are shown | Links of a pull request | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests are shown | Pull request without a published review | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests are shown | Request from the list | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests are shown | Pull request is in the queue already | integration | no | the page with a played server (MSW) | — |
| review-pages | The open pull requests are shown | No open pull request | integration | no | the page with a played server (MSW) | — |
| management-pages | The repositories are managed on a page | Turn a repository on | integration | no | the page with a played server (MSW) | — |
| management-pages | The repositories are managed on a page | Turn a repository off on the page | integration | yes | the page with a played server (MSW) | — |
| management-pages | The repositories are managed on a page | Number of waiting reviews in the question | integration | no | the page with a played server (MSW) | — |
| management-pages | The repositories are managed on a page | Repository is off by the server file | integration | no | the page with a played server (MSW) | — |
| management-pages | The repositories are managed on a page | Own rules of a repository | integration | no | the page with a played server (MSW) | — |
| management-pages | The repositories are managed on a page | Open the rules | integration | no | the page with a played server (MSW) | — |
| management-pages | The repositories are managed on a page | No repository yet | integration | no | the page with a played server (MSW) | — |
| management-pages | The rules of a repository are changed on a page | Save rules | integration | yes | the page with a played server (MSW) | — |
| management-pages | The rules of a repository are changed on a page | Remove an own rule | integration | no | the page with a played server (MSW) | — |
| management-pages | The rules of a repository are changed on a page | Names of the places | integration | no | the page with a played server (MSW) | — |
| management-pages | The rules of a repository are changed on a page | Own rule is not in use | integration | no | the page with a played server (MSW) | — |
| management-pages | The rules of a repository are changed on a page | Wrong rule | integration | no | the page with a played server (MSW) | — |
| management-pages | The rules of a repository are changed on a page | Empty number or language | integration | no | the page with a played server (MSW) | — |
| management-pages | The rules of a repository are changed on a page | Wrong expression on the page | integration | no | the page with a played server (MSW) | — |
| management-pages | The rules of a repository are changed on a page | List in a rule | integration | no | the page with a played server (MSW) | — |
| management-pages | The rules of a repository are changed on a page | Nothing was changed | integration | no | the page with a played server (MSW) | — |
| management-pages | The rules of a repository are changed on a page | Rules of a repository that does not exist | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Save a common setting | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Save the text settings | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Choose the effort | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Remove a common setting | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Wrong common setting | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Wrong model on the page | integration | no | the page with a played server (MSW) | — |
| management-pages | The common settings are changed on a page | Approval on the page | integration | no | the page with a played server (MSW) | — |
| management-pages | The log is shown on a page | Filter the log | integration | no | the page with a played server (MSW) | — |
| management-pages | The log is shown on a page | Problem in the log | integration | no | the page with a played server (MSW) | — |
| management-pages | The log is shown on a page | Next page of the log | integration | no | the page with a played server (MSW) | — |
| management-pages | The log is shown on a page | Wrong period of the log | integration | no | the page with a played server (MSW) | — |
| management-pages | The log is shown on a page | No entry matches | integration | no | the page with a played server (MSW) | — |
| management-pages | The accounts are managed on a page | Create an account on the page | integration | no | the page with a played server (MSW) | — |
| management-pages | The accounts are managed on a page | Own account in the list | integration | no | the page with a played server (MSW) | — |
| management-pages | The accounts are managed on a page | Wrong login on the page | integration | no | the page with a played server (MSW) | — |
| management-pages | The accounts are managed on a page | Login is taken | integration | no | the page with a played server (MSW) | — |
| management-pages | The accounts are managed on a page | Short password on the page | integration | no | the page with a played server (MSW) | — |
| management-pages | The accounts are managed on a page | Block an account on the page | integration | yes | the page with a played server (MSW) | — |
| management-pages | The accounts are managed on a page | Unblock an account on the page | integration | no | the page with a played server (MSW) | — |
| management-pages | The accounts are managed on a page | New password on the page | integration | no | the page with a played server (MSW) | — |
| management-pages | The accounts are managed on a page | Close a dialog of the accounts | integration | no | the page with a played server (MSW) | — |
| management-pages | The own password is changed on the page | Change the own password | integration | no | the page with a played server (MSW) | — |
| management-pages | The own password is changed on the page | Present password is wrong | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The limits are read from the reviews | Limits after a review | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports limits | — |
| subscription-limits | The limits are read from the reviews | Limits after a review | manual | no | one real review on the installed product | cannot be automated: the check needs the real token of the subscription, and the form of the report is not documented |
| subscription-limits | The limits are read from the reviews | Review that fails later | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports limits | — |
| subscription-limits | The limits are read from the reviews | Run without limits | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports limits | — |
| subscription-limits | The subscription page shows the limits | Present limits | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The subscription page shows the limits | Reset time has passed | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The subscription page shows the limits | No limit data | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The subscription page shows the limits | Limit is used up before the first report | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The subscription page shows the limits | Weekly reset has passed | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The used share of every week is kept | Two reports in one week | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock; the page with a played server (MSW) | — |
| subscription-limits | The used share of every week is kept | New week | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock; the page with a played server (MSW) | — |
| subscription-limits | The used share of every week is kept | Bars of the weeks | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock; the page with a played server (MSW) | — |
| subscription-limits | The used share of every week is kept | More than 8 weeks | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock; the page with a played server (MSW) | — |
| subscription-limits | The used share of every week is kept | Week with a used-up limit | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock; the page with a played server (MSW) | — |
| subscription-limits | The used share of every week is kept | Week without a review | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock; the page with a played server (MSW) | — |
| subscription-limits | The queue waits for the reset of a limit | Limit is used up | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports a used-up limit | — |
| subscription-limits | The queue waits for the reset of a limit | Queue goes on after the reset | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports a used-up limit | — |
| subscription-limits | The queue waits for the reset of a limit | Both limits are used up | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports a used-up limit | — |
| subscription-limits | The queue waits for the reset of a limit | Refused below 100% | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports a used-up limit | — |
| subscription-limits | The queue waits for the reset of a limit | Running review at the limit | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports a used-up limit | — |
| subscription-limits | The queue waits for the reset of a limit | Request during the wait | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports a used-up limit | — |
| subscription-limits | The queue waits for the reset of a limit | Restart during the wait | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports a used-up limit | — |
| subscription-limits | A used-up limit costs no attempt | Refused because of a limit | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock that ends with the error `limit` | — |
| subscription-limits | A used-up limit costs no attempt | Refused because of a limit | manual | no | the real subscription at its limit | cannot be automated: a real limit cannot be used up on demand |
| subscription-limits | A used-up limit costs no attempt | Refused at the third attempt | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock that ends with the error `limit` | — |
| subscription-limits | A used-up limit costs no attempt | Cancelled at the limit | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that ends with the error `limit` | — |
| subscription-limits | The wait can end early | Bigger subscription | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that answers the hourly question | — |
| subscription-limits | The wait can end early | Limit is still used up | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that answers the hourly question | — |
| subscription-limits | The wait can end early | Unknown reset time | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that answers the hourly question | — |
| subscription-limits | The pages show a used-up limit | Notice on the queue | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The pages show a used-up limit | Notice on the subscription page | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The pages show a used-up limit | Notice for both limits | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The pages show a used-up limit | Notice without a name and a time | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The pages show a used-up limit | Notice without waiting reviews | integration | no | the page with a played server (MSW) | — |
| subscription-limits | The pages show a used-up limit | Notice after the reset | integration | no | the page with a played server (MSW) | — |
| review-tokens | The tokens of a review are saved | Tokens of one attempt | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports tokens | — |
| review-tokens | The tokens of a review are saved | Tokens of two attempts | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports tokens | — |
| review-tokens | The tokens of a review are saved | Attempt without a report | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that reports tokens | — |
| review-tokens | The pages show tokens | Form of the numbers | unit | no | the page with a played server (MSW) | — |
| review-tokens | The pages show tokens | Unknown tokens | integration | no | the page with a played server (MSW) | — |
| review-tokens | The pages show tokens | Tokens of a period | integration | no | the page with a played server (MSW) | — |
| review-tokens | The pages show tokens | Tokens by repository | integration | no | the page with a played server (MSW) | — |
| review-tokens | The pages show tokens | Only unknown tokens | integration | no | the page with a played server (MSW) | — |
| review-tokens | The pages show tokens | Average with unknown tokens | integration | no | the page with a played server (MSW) | — |
| review-signals | A reaction shows the state of the review | Review comes into the queue | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps reactions | — |
| review-signals | A reaction shows the state of the review | Review starts | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps reactions | — |
| review-signals | A reaction shows the state of the review | Review starts | manual | no | a pull request on GitHub with the installed App | cannot be automated: the check needs the real rights of the GitHub App for reactions |
| review-signals | A reaction shows the state of the review | Review ends | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps reactions | — |
| review-signals | A reaction shows the state of the review | Attempt fails and the review waits again | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps reactions | — |
| review-signals | A reaction shows the state of the review | Waiting review is cancelled | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps reactions | — |
| review-signals | A reaction shows the state of the review | New commit while the review waits | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps reactions | — |
| review-signals | A reaction shows the state of the review | Reaction of a person | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps reactions | — |
| review-signals | A late review is explained in a comment | Comment about the delay | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps comments | — |
| review-signals | A late review is explained in a comment | Comment about the delay | manual | no | a pull request on GitHub while a real limit is used up | cannot be automated: the check needs the real GitHub App and a used-up limit |
| review-signals | A late review is explained in a comment | Pull request during the delay | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps comments | — |
| review-signals | A late review is explained in a comment | Comment without a time | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps comments | — |
| review-signals | A late review is explained in a comment | Reset time changes | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps comments | — |
| review-signals | A late review is explained in a comment | Late review starts | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps comments | — |
| review-signals | A late review is explained in a comment | Late review is cancelled | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps comments | — |
| review-signals | A late review is explained in a comment | Restart with a comment | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that keeps comments | — |
| review-signals | A signal never stops a review | GitHub refuses the reaction | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock that refuses signals | — |
| review-signals | A signal never stops a review | GitHub refuses to delete the comment | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that refuses signals | — |
| review-signals | A signal never stops a review | Comment was deleted by a person | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock that refuses signals | — |
| review-signals | Signals can be switched off | Signals in a dry run | integration | no | the stubs of GitHub and the model in `tests/support.py` | — |
| review-signals | Signals can be switched off | Reactions switched off | integration | no | the stubs of GitHub and the model in `tests/support.py` | — |
| review-signals | Signals can be switched off | App was removed | integration | no | the stubs of GitHub and the model in `tests/support.py` | — |
| review-queue | Every review has one state | Limit refusal is not a failed attempt | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock | — |
| review-queue | The order of the queue is fixed | Moved review goes before requests | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock | — |
| review-status | The status shows the verdict | Review waits for a limit | integration | yes | embedded PostgreSQL, the stub of the reviewer, a steered clock | — |
| review-status | The status shows the verdict | Review waits for a limit without a time | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock | — |
| review-status | The status shows the verdict | Repeated review waits for a limit | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock | — |
| review-status | The status shows the verdict | New commit during the delay | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock | — |
| review-status | The status shows the verdict | Late review is cancelled by a team lead | integration | no | embedded PostgreSQL, the stub of the reviewer, a steered clock | — |

## Exclusions

| Capability | Scenario | Reason |
|---|---|---|
| user-access | Data without a session | behaviour unchanged, covered by `apps/api/tests/test_access.py` |
| user-access | Action without a session | behaviour unchanged, covered by `apps/api/tests/test_access.py` |
| review-queue | Successful review | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-queue | Attempt fails and attempts are left | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-queue | Last attempt fails | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-queue | Nothing to review again | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-queue | Requested review after a merge of the base branch | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-queue | Order of arrival | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-queue | Several pull requests from one run of the timer | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-queue | Requested review goes first | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-queue | Two requests | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-queue | Request ends a pause | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-queue | Quiet time does not hold others | behaviour unchanged, covered by the tests of the queue in `apps/api/tests/` |
| review-status | Review in progress | behaviour unchanged, covered by `tests/test_review_status.py` |
| review-status | Ready pull request | behaviour unchanged, covered by `tests/test_review_status.py` |
| review-status | Pull request with findings | behaviour unchanged, covered by `tests/test_review_status.py` |
| review-status | Not ready with no findings | behaviour unchanged, covered by `tests/test_review_status.py` |

## Requirement trace

| Capability | Requirement | Sources |
|---|---|---|
| web-app | A team lead signs in on a page | [Q3][Q5][Q11][Q12] |
| web-app | Every section needs a session | [Q3] |
| web-app | The navigation leads to nine sections | [Q3][Q11] |
| web-app | Every page shows the state of the bot | [Q11][Q12] |
| web-app | The interface has a dark and a light theme | [Q6][D1] |
| web-app | Every section works on a phone | [Q7][D1] |
| web-app | Loading is visible | [Q12] |
| web-app | An error offers a new try | [Q12] |
| web-app | A refused action says why | [Q12] |
| web-app | Three actions ask for a confirmation | [Q13] |
| web-app | Times are in UTC | [Q11] |
| user-access | Everything needs a sign-in | [Q3][Q20] |
| review-pages | The overview shows the statistics | [Q3][Q9][Q11] |
| review-pages | The queue shows running reviews with their steps | [Q3][Q11] |
| review-pages | The queue shows why a review waits | [Q3][Q11][Q14] |
| review-pages | The queue shows failed reviews | [Q3][Q11] |
| review-pages | A team lead asks for a review on the page | [Q3][Q11] |
| review-pages | A team lead moves a review to the front | [Q11] |
| review-pages | A team lead cancels a review on the page | [Q11][Q13] |
| review-pages | The list of reviews can be filtered | [Q3][Q11][Q12] |
| review-pages | One review has a page | [Q3][Q11] |
| review-pages | The open pull requests are shown | [Q3][Q11] |
| management-pages | The repositories are managed on a page | [Q3][Q11][Q13] |
| management-pages | The rules of a repository are changed on a page | [Q3][Q11][Q12] |
| management-pages | The common settings are changed on a page | [Q3][Q11] |
| management-pages | The log is shown on a page | [Q3][Q11][Q12] |
| management-pages | The accounts are managed on a page | [Q3][Q11][Q13] |
| management-pages | The own password is changed on the page | [Q3][Q11] |
| subscription-limits | The limits are read from the reviews | [Q4][Q9] |
| subscription-limits | The subscription page shows the limits | [Q4][Q9] |
| subscription-limits | The used share of every week is kept | [Q4][Q9] |
| subscription-limits | The queue waits for the reset of a limit | [Q14] |
| subscription-limits | A used-up limit costs no attempt | [Q14] |
| subscription-limits | The wait can end early | [Q14] |
| subscription-limits | The pages show a used-up limit | [Q14] |
| review-tokens | The tokens of a review are saved | [Q10] |
| review-tokens | The pages show tokens | [Q10] |
| review-signals | A reaction shows the state of the review | [Q15][Q17][Q19] |
| review-signals | A late review is explained in a comment | [Q16][Q18] |
| review-signals | A signal never stops a review | [Q15][Q18] |
| review-signals | Signals can be switched off | [Q15] |
| review-queue | Every review has one state | [Q14] |
| review-queue | The order of the queue is fixed | [Q11] |
| review-status | The status shows the verdict | [Q16][Q18] |

## Environment

- The tests of the server need `uv` and `git`, as today. PostgreSQL and Redis come with the packages. The tests of the
  interface need Node.js 22 and npm. No test needs Docker or the internet; GitHub and the model are always stubs.
- Test commands: `uv run pytest <file>` for Python and `npm --prefix apps/web test -- <file>` for TypeScript, with the
  file relative to `apps/web`.
- The two phone scenarios need a real layout. They run in Chromium through the browser mode of Vitest. The machine of
  the developer has this Chromium already.
- E2E: real server, chosen by the developer. The server starts on an empty test database with embedded PostgreSQL and
  Redis and the stub of the reviewer. The main paths: sign in; request, move and cancel a review; change a rule; block an
  account; the notice about a used-up limit.
- The start check before the first task needs a command that starts the product. The README has only the one with Docker,
  and this machine has no Docker. So the developer chooses the way before the first task.
- Assumed without a question: the critical scenarios are those about access, about actions that stop or change work of
  others, about the wait for a limit without a lost attempt, and about the signals on GitHub; the test data are built by
  the tests; four checks with the real subscription and GitHub App go to QA after the installation.
- Running application: yes
