# Spec Delta

## ADDED Requirements

### Requirement: A team lead turns a repository on or off
The server SHALL let a team lead turn a repository off and on again. The bot starts no review in a repository that is
off. `skip_repos` in the server file is stronger than the team lead.

#### Scenario: Turn a repository off
- **WHEN** a team lead turns off a repository that has one running and one waiting review
- **THEN** the running review finishes
- **AND** the waiting review has the state `cancelled` with the reason "The repository was turned off"

#### Scenario: Turn a repository on
- **WHEN** a team lead turns a repository on and a new pull request is opened in it
- **THEN** the answer to the team lead is 200 and the queue holds a waiting review of the pull request

#### Scenario: Turn an unknown repository off
- **WHEN** a team lead turns off a repository on which the App is not installed
- **THEN** the answer is 404

#### Scenario: Pull request opened while the repository was off
- **WHEN** a pull request was opened while its repository was off, and a team lead turns the repository on
- **THEN** the queue holds a waiting review of the pull request at the latest 15 minutes later

#### Scenario: Repository in the skip list of the server
- **WHEN** `skip_repos` of the server file covers a repository and a team lead turns it on
- **THEN** the answer is 409 with the text "The server file turns this repository off"

### Requirement: The repositories are listed
The server SHALL list all repositories of the App. Each one has its name, whether it is on, and whether the team lead
or the server file turned it off.

#### Scenario: List with a repository that is off
- **WHEN** one repository is on, a team lead turned off a second one and `skip_repos` covers a third one
- **THEN** the list holds the three repositories as on, off by a team lead and off by the server file

#### Scenario: No repositories
- **WHEN** the App is not installed on any repository
- **THEN** the answer is 200 with an empty list

### Requirement: A team lead sets the rules of one repository
The server SHALL let a team lead set for one repository the settings that `.pr-review.json` accepts, with the same
types and limits. `language` has 1 to 50 characters. A change applies to the next review that starts.

#### Scenario: Set a rule
- **WHEN** a team lead sets `max_findings` of a repository to 5
- **THEN** the answer is 200, the next review of this repository uses 5, and other repositories keep their value

#### Scenario: Remove a rule
- **WHEN** a team lead removes the value of `language` of a repository, and its `.pr-review.json` sets "Russian"
- **THEN** the next review of this repository is written in "Russian"

#### Scenario: Value outside the limits
- **WHEN** a team lead sets `max_findings` to 21 and `language` to "German" in one request
- **THEN** the answer is 422 and names `max_findings`
- **AND** neither value is saved

#### Scenario: Rules of an unknown repository
- **WHEN** a team lead sets a rule of a repository on which the App is not installed
- **THEN** the answer is 404

#### Scenario: Wrong expression
- **WHEN** a team lead sets `skip_titles`, `skip_base_branches` or `skip_head_branches` to a list with the wrong
  expression `[`, for one repository, or `skip_titles` for all repositories
- **THEN** the answer is 422 and names the setting

#### Scenario: Source of a value
- **WHEN** a team lead reads the settings of a repository
- **THEN** each setting has its value in use and the place that the value comes from

### Requirement: A team lead sets the common settings
The server SHALL let a team lead set for all repositories only `max_parallel` (1 to 10), `quiet_minutes` (0 to 120),
`max_findings` (1 to 20), `min_confidence` (0 to 10), `language` (1 to 50 characters), `model`, `effort` (`low`,
`medium`, `high`, `xhigh`, `max`) and `skip_titles`. A model name has 1 to 100 letters, digits, dots and hyphens and
starts with a letter.

#### Scenario: Common setting
- **WHEN** a team lead sets the common `min_confidence` to 8 and no other place sets it
- **THEN** the answer is 200 and the next review of every repository uses 8

#### Scenario: Common number outside the limits
- **WHEN** a team lead sets `max_parallel` to 11
- **THEN** the answer is 422 and the value does not change

#### Scenario: Wrong model or effort
- **WHEN** a team lead sets `model` to "--help" or `effort` to "huge"
- **THEN** the answer is 422 and names the setting
- **AND** the value does not change

#### Scenario: Wrong type of a common setting
- **WHEN** a team lead sets `quiet_minutes` to the text "5"
- **THEN** the answer is 422 and names `quiet_minutes`

#### Scenario: Unknown setting
- **WHEN** a team lead sets `colour` for all repositories or for one
- **THEN** the answer is 422 and names `colour`

#### Scenario: Remove a common value
- **WHEN** a team lead removes the common value of `model` and the server settings set "opus"
- **THEN** the next review uses "opus"

### Requirement: Approval cannot be changed through the server
The server SHALL refuse to change the approval settings, the settings of the App and the paths. Only the server file
sets them. A team lead can read the approval settings.

#### Scenario: Change of an approval setting
- **WHEN** a team lead sets `approve_max_changed_lines`, `approve_others`, `approve_needs_ci` or
  `approve_block_sensitive`, for all repositories or for one
- **THEN** the answer is 422 and names the setting
- **AND** the value of the server file stays in use

#### Scenario: Read the approval settings
- **WHEN** a team lead reads the common settings
- **THEN** the answer holds the approval settings marked as read-only
- **AND** it holds no key path of the App and no secret

## MODIFIED Requirements

### Requirement: The order of the settings is fixed
For one setting the bot SHALL use the last of these places that has it: common settings, server settings, common
values of the team leads, the repository's file, the team leads' values for this repository, server settings for this
repository.

#### Scenario: File against the common places
- **WHEN** `language` is "English" in the common settings, "German" in the server settings, "French" in the common
  values of the team leads and "Russian" in the file
- **THEN** the bot uses "Russian"

#### Scenario: Dashboard against the server settings
- **WHEN** `language` is "German" in the server settings and "French" in the common values of the team leads, and the
  file does not set it
- **THEN** the bot uses "French"

#### Scenario: Team lead against the file
- **WHEN** the file sets `language` to "Russian" and a team lead sets it to "German" for this repository
- **THEN** the bot uses "German"

#### Scenario: Server settings for one repository
- **WHEN** the file sets `language` to "Russian", a team lead sets it to "German" for this repository, and the server
  sets it to "Spanish" for this repository
- **THEN** the bot uses "Spanish"
