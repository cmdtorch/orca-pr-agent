# management-pages Specification

## Purpose

Lets team leads turn repositories on and off, change the rules and common settings, read the log and manage the accounts
on the page.

## Requirements

### Requirement: The repositories are managed on a page
The interface SHALL list the repositories of the App by name, each with its state, the number of its own rules and a
switch for reviews.

#### Scenario: Turn a repository on
- **WHEN** a team lead presses the switch of a repository that a team lead turned off
- **THEN** the repository shows "On" without a question

#### Scenario: Turn a repository off on the page
- **WHEN** 1 review of a repository waits and a team lead presses its switch
- **THEN** the question "Turn off" with the name of the repository says "1 waiting review of this repository will be
  cancelled. A running review finishes."
- **AND** after "Turn off" the repository shows "Off", and after "Keep it on" it stays "On"

#### Scenario: Number of waiting reviews in the question
- **WHEN** a team lead presses the switch of a repository with no waiting review, or with 2
- **THEN** the question says "No review of this repository waits. A running review finishes.", or "2 waiting reviews of
  this repository will be cancelled. A running review finishes."

#### Scenario: Repository is off by the server file
- **WHEN** the server file turns a repository off
- **THEN** it shows "Off by the server file" and its switch cannot be pressed

#### Scenario: Own rules of a repository
- **WHEN** the team leads have set 3 rules for one repository and none for another
- **THEN** they show "3 rules" and "—"

#### Scenario: Open the rules
- **WHEN** a team lead presses "Rules" at a repository
- **THEN** the page with the rules of this repository opens, and its link "Repositories" leads back

#### Scenario: No repository yet
- **WHEN** the App is installed on no repository
- **THEN** the page shows "No repositories yet" and "Install the GitHub App on a repository. It shows up here after
  that."

### Requirement: The rules of a repository are changed on a page
The interface SHALL show every rule of a repository with the value in use and the place that it comes from. "Save
changes" sends only the rules that were changed, all of them in one request.

#### Scenario: Save rules
- **WHEN** a team lead changes the largest number of findings from 10 to 5, adds the base branch `^legacy/`, turns
  "Skip drafts" off and presses "Save changes"
- **THEN** the page shows "Saved", and these three rules show "This repository"
- **AND** the other rules keep their place

#### Scenario: Remove an own rule
- **WHEN** a team lead presses "Remove" at a rule with the place "This repository" and the common value is 8
- **THEN** the rule shows 8 with the place "Common value" and has no button "Remove"

#### Scenario: Names of the places
- **WHEN** rules come from the default values, the server settings, the common values of the team leads, the file of the
  repository and the own rules of the repository
- **THEN** they show "Default", "Server settings", "Common value", ".pr-review.json" and "This repository"

#### Scenario: Own rule is not in use
- **WHEN** a team lead set a rule to 5 and the server settings set it to 8 for this repository
- **THEN** the rule shows 8 with "Server settings", the text "Your value 5 is not in use" and the button "Remove"

#### Scenario: Wrong rule
- **WHEN** a team lead enters 25 as the largest number of findings, changes the language and presses "Save changes"
- **THEN** the field shows "`max_findings` must be a whole number from 1 to 20", both entered values stay in their fields,
  and nothing is saved

#### Scenario: Empty number or language
- **WHEN** a team lead empties "Largest number of findings", or empties "Language", and presses "Save changes"
- **THEN** the field shows "`max_findings` must be a whole number from 1 to 20", or "`language` must be a text of 1 to 50
  characters", and nothing is saved

#### Scenario: Wrong expression on the page
- **WHEN** a team lead enters `[` in "Skip titles" and presses "Save changes"
- **THEN** the field shows a text that begins with "`skip_titles` holds a wrong regular expression: [", and nothing is
  saved

#### Scenario: List in a rule
- **WHEN** a team lead enters `^a{1,2}$` and `^b$` on two lines of "Skip titles", with an empty line between them, and
  saves
- **THEN** the rule has exactly these two expressions

#### Scenario: Nothing was changed
- **WHEN** no value on the page differs from the saved one
- **THEN** "Save changes" cannot be pressed

#### Scenario: Rules of a repository that does not exist
- **WHEN** a team lead opens the rules of a repository that the App does not have
- **THEN** the page shows "The repository does not exist" and a link to the repositories

### Requirement: The common settings are changed on a page
The interface SHALL show the common settings in the same way as the rules of a repository, and the settings of the
automatic approval as text that cannot be changed.

#### Scenario: Save a common setting
- **WHEN** a team lead changes "Reviews at one time" to 3 and presses "Save changes"
- **THEN** the page shows "Saved" and the setting shows 3 with the place "Team leads"

#### Scenario: Save the text settings
- **WHEN** a team lead sets "Language" to `German`, chooses `sonnet` as "Model", enters two lines in "Skip titles" and presses
  "Save changes"
- **THEN** the page shows "Saved", and the three settings show these values with the place "Team leads"

#### Scenario: Choose the effort
- **WHEN** a team lead opens the field "Effort"
- **THEN** it offers exactly low, medium, high, xhigh and max

#### Scenario: Remove a common setting
- **WHEN** a team lead presses "Remove" at a setting with the place "Team leads" and the server settings have the value 1
- **THEN** the setting shows 1 with the place "Server settings"

#### Scenario: Wrong common setting
- **WHEN** a team lead enters 11 as "Reviews at one time" and presses "Save changes"
- **THEN** the field shows "`max_parallel` must be a whole number from 1 to 10", and nothing is saved

#### Scenario: Wrong model on the page
- **WHEN** a team lead chooses "Other" as "Model", enters `my model` or nothing, and presses "Save changes"
- **THEN** the field shows "`model` must have 1 to 100 letters, digits, dots and hyphens, and start with a letter", and
  nothing is saved

#### Scenario: Approval on the page
- **WHEN** a team lead opens the settings
- **THEN** the four settings of the automatic approval show their values and the mark "Read-only. Only the server file
  changes it."

#### Scenario: Choose the model
- **WHEN** a team lead opens the field "Model"
- **THEN** it offers exactly opus, sonnet, haiku, fable and Other

#### Scenario: Field for the exact name
- **WHEN** the model is `opus` and a team lead chooses "Other" as "Model"
- **THEN** the empty field "Exact name of the model" appears

#### Scenario: Exact name of a model
- **WHEN** a team lead chooses "Other" as "Model", enters `claude-opus-5-6` and presses "Save changes"
- **THEN** the page shows "Saved", and "Model" shows "Other" and `claude-opus-5-6` with the place "Team leads"

#### Scenario: Model that is not in the choice
- **WHEN** the server settings set `claude-opus-5-6` and a team lead opens the settings
- **THEN** "Model" shows "Other" and `claude-opus-5-6`, and "Save changes" cannot be pressed

#### Scenario: Back from another model
- **WHEN** a team lead chooses "Other" and then `opus` as "Model"
- **THEN** the field for the name is gone, and "Save changes" saves `opus`

### Requirement: The log is shown on a page
The interface SHALL list the log, 100 entries on a page, the newest first, with time, repository, text and the login of
the team lead. The filters are repository, a period of days and "Only problems". They are empty at first and part of
the address.

#### Scenario: Filter the log
- **WHEN** a team lead chooses a repository, a period and "Only problems"
- **THEN** the list and its total hold only the problems of this repository in this period

#### Scenario: Problem in the log
- **WHEN** an entry is a problem
- **THEN** it differs from the other entries by its colour and by the mark "Problem"

#### Scenario: Next page of the log
- **WHEN** 130 entries match and a team lead presses "Next" on page 1
- **THEN** the list shows "101–130 of 130", and "Previous" leads back to page 1

#### Scenario: Wrong period of the log
- **WHEN** the first day is after the last day
- **THEN** the page shows "The first day is after the last day" at the filter and keeps the list that is on the screen

#### Scenario: No entry matches
- **WHEN** no entry matches the filters
- **THEN** the page shows "No entries found", "No entry matches these filters." and the button "Clear filters", which
  empties all filters

### Requirement: The accounts are managed on a page
The interface SHALL list the accounts with login, state and last sign-in. Every other account has the buttons "New
password" and "Block" or "Unblock". The own account has the mark "You" and only the button "Change password".

#### Scenario: Create an account on the page
- **WHEN** a team lead presses "New account", enters a new login and a password of 12 characters and presses "Create
  account"
- **THEN** the dialog closes and the list shows the login with the state "Active" and the last sign-in "Never"

#### Scenario: Own account in the list
- **WHEN** the team lead `anna` opens the accounts and presses "Change password" at the own login
- **THEN** the dialog for the own password opens
- **AND** the own account shows "You" and has no buttons "New password" and "Block"

#### Scenario: Wrong login on the page
- **WHEN** a team lead creates an account with the login `an na`
- **THEN** the dialog stays open and the login field shows "A login has 3 to 32 letters, digits, dots, hyphens or
  underscores"

#### Scenario: Login is taken
- **WHEN** a team lead creates an account with a login that exists
- **THEN** the dialog stays open and the login field shows "This login exists already"

#### Scenario: Short password on the page
- **WHEN** a team lead enters a password of 11 characters in the dialog for a new account, a new password or the own
  password and presses its button
- **THEN** the field of this password shows "The password needs at least 12 characters", and no request is sent

#### Scenario: Block an account on the page
- **WHEN** a team lead presses "Block" at the account `pavel`
- **THEN** the question "Block pavel?" says "pavel is signed out at once and cannot sign in again."
- **AND** after "Block" the account shows "Blocked", and after "Keep it active" it stays "Active"

#### Scenario: Unblock an account on the page
- **WHEN** a team lead presses "Unblock" at a blocked account
- **THEN** the account shows "Active" without a question

#### Scenario: New password on the page
- **WHEN** a team lead presses "New password" at `pavel`, enters 12 characters and presses "Set password"
- **THEN** the dialog closes and the page shows "pavel has a new password"

#### Scenario: Close a dialog of the accounts
- **WHEN** a team lead enters values in the dialog for a new account, a new password or the own password and presses
  "Close"
- **THEN** the dialog closes and nothing changes, and the fields are empty when it opens again

### Requirement: The own password is changed on the page
The interface SHALL offer the change of the own password on the accounts page and by the login in the header of every
page. It asks for the present password.

#### Scenario: Change the own password
- **WHEN** a team lead presses the own login in the header, enters the correct present password and a new one of 12
  characters and presses "Change password"
- **THEN** the dialog closes, the page shows "Your password was changed" and the team lead stays signed in

#### Scenario: Present password is wrong
- **WHEN** a team lead enters a wrong present password
- **THEN** the dialog stays open and the field of the present password shows "The present password is wrong"

### Requirement: The repositories can be filtered
The interface SHALL find the repositories by a part of the name and filter them by the state "On" or "Off". A repository
that the server file turned off counts as "Off".

#### Scenario: Search a repository
- **WHEN** the repositories are `acme/core-billing` and `acme/docs-site` and a team lead enters `BILL`
- **THEN** the list shows only `acme/core-billing`

#### Scenario: Repositories that are off
- **WHEN** a team lead chooses "Off", one repository was turned off by a team lead and one by the server file
- **THEN** the list shows both and no repository that is on

### Requirement: The log can be searched on the page
The interface SHALL find the entries of the log by a part of the text, together with the filters of the log.

#### Scenario: Search the log
- **WHEN** a team lead enters `signature` and turns "Only problems" on
- **THEN** the list and its total hold only the problems with this word in the text

#### Scenario: Search the log without a result
- **WHEN** no entry holds the text and a team lead presses "Clear filters"
- **THEN** the page has shown "No entries found", and now the search and all filters are empty and all entries show

### Requirement: The accounts can be filtered
The interface SHALL find the accounts by a part of the login and filter them by the state "Active" or "Blocked".

#### Scenario: Search an account
- **WHEN** the logins are `anna` and `pavel` and a team lead enters `AN`
- **THEN** the list shows only `anna`

#### Scenario: Blocked accounts
- **WHEN** a team lead chooses "Blocked"
- **THEN** the list shows only the blocked accounts
