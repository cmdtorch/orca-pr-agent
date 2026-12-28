# repository-settings Specification

## Purpose

Lets the team of a repository set a safe part of the bot's settings in a file of the repository, while approval,
limits and access stay with the owner of the server.

## Requirements

### Requirement: A repository sets a fixed list of settings
The bot SHALL accept from `.pr-review.json` only `language`, `skip_drafts`, `skip_titles`, `skip_base_branches`,
`skip_head_branches`, `skip_authors`, `skip_labels`, `diff_ignore`, `context_files`, `max_findings`, `min_confidence`
and `quiet_minutes`.

#### Scenario: Accepted settings
- **WHEN** the file sets all 12 accepted settings to allowed values that differ from the common ones
- **THEN** the bot works with the 12 values of the file

#### Scenario: Settings of the server
- **WHEN** the file sets `approve_others`, `approve_needs_ci`, `approve_block_sensitive`, `approve_max_changed_lines`,
  `status_check`, `dry_run`, `skip_bots`, `model`, `effort`, `max_parallel`, `github_app` and `claude_config_dir`
- **THEN** the bot keeps the server's value of each of them

#### Scenario: Another repository in the file
- **WHEN** the file sets `repo` to the name of another repository
- **THEN** the bot still works on the repository that holds the file

### Requirement: Values of a wrong type are ignored
The bot SHALL ignore a value whose type is wrong and keep the common value. The other settings of the file still count.

#### Scenario: Wrong types
- **WHEN** the file sets `max_findings` to "5", `quiet_minutes` to true, `skip_drafts` to 0, `skip_labels` to
  "wip", `skip_authors` to a list with a number, and `language` to "Russian"
- **THEN** the bot uses only `language` from the file

#### Scenario: File is not an object
- **WHEN** the file holds a JSON list
- **THEN** the bot uses the common settings

### Requirement: Numbers stay within limits
The bot SHALL move a number outside its limits to the nearest limit: `max_findings` 1 to 20, `min_confidence` 0 to 10,
`quiet_minutes` 0 to 120.

#### Scenario: Numbers above the limits
- **WHEN** the file sets `max_findings` to 100, `min_confidence` to 11 and `quiet_minutes` to 500
- **THEN** the bot uses 20, 10 and 120

#### Scenario: Numbers below the limits
- **WHEN** the file sets `max_findings` to 0, `min_confidence` to -1 and `quiet_minutes` to -5
- **THEN** the bot uses 1, 0 and 0

### Requirement: The order of the settings is fixed
For one setting the bot SHALL use the last of these places that has it: common settings, server settings, dashboard,
the repository's file, server settings for this repository.

#### Scenario: File against the common places
- **WHEN** `language` is "English" in the common settings, "German" in the server settings, "French" in the dashboard
  and "Russian" in the file
- **THEN** the bot uses "Russian"

#### Scenario: Dashboard against the server settings
- **WHEN** `language` is "German" in the server settings and "French" in the dashboard, and the file does not set it
- **THEN** the bot uses "French"

#### Scenario: Server settings for one repository
- **WHEN** the file sets `language` to "Russian" and the server sets it to "Spanish" for this repository
- **THEN** the bot uses "Spanish"

### Requirement: The file comes from the default branch
The bot SHALL read the file from the default branch of the repository, so that a pull request cannot change the
settings of its own review.

#### Scenario: Pull request changes the file
- **WHEN** the default branch sets `language` to "Russian" and the pull request changes it to "French"
- **THEN** the review of the pull request is written in "Russian"

### Requirement: The file is read again every 15 minutes
The bot SHALL read the file again when its last reading is 15 minutes old. A problem with the reading does not stop the
reviews.

#### Scenario: Changed file within 15 minutes
- **WHEN** the file changed and the bot read it 14 minutes ago
- **THEN** the bot uses the earlier values

#### Scenario: Changed file after 15 minutes
- **WHEN** the file changed and the bot read it 16 minutes ago
- **THEN** the bot uses the new values

#### Scenario: Deleted file
- **WHEN** the file was deleted and the bot read it 16 minutes ago
- **THEN** the bot uses the common settings

#### Scenario: GitHub does not answer
- **WHEN** the last reading is 16 minutes old and GitHub answers with an error other than "not found"
- **THEN** the bot uses the earlier values

#### Scenario: File is not JSON
- **WHEN** the file holds text that is not JSON
- **THEN** the bot uses the common settings and writes the problem to its log
