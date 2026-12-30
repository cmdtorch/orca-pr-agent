# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
