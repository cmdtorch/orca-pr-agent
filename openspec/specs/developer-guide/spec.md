# developer-guide Specification

## Purpose

Explains the bot to the developers whose repository it reviews: how it works, what to do with a finding, how to prepare a
repository, how to change the settings and what to do when something is wrong.

## Requirements

### Requirement: Everybody can open the guide
The interface SHALL show the guide at `/guide` without a session. The guide holds no data of the product and sends no
request to the API. All other pages still need a session. The sign-in page has a link to the guide.

#### Scenario: Guide without a session
- **WHEN** somebody without a session opens the address of any section of the guide
- **THEN** the section shows, and the page sends no request to the API

#### Scenario: Guide stays apart from the sections
- **WHEN** somebody without a session opens a section for team leads
- **THEN** the sign-in page shows

#### Scenario: Way from the sign-in page
- **WHEN** a developer without an account presses "Read the guide" on the sign-in page
- **THEN** the first section of the guide shows

### Requirement: The guide has five sections
The guide SHALL have the sections "How it works", "Work with findings", "Set up your repository", "Settings" and
"Something is wrong?". Each one has its own address and a link to the next one. The last one links to the full guide on
GitHub.

#### Scenario: Open a section of the guide
- **WHEN** a developer presses a section in the menu of the guide
- **THEN** the section shows and is marked as the current one

#### Scenario: Way through the guide
- **WHEN** a developer presses "Next" at the end of each section
- **THEN** the sections show in their order, and the last one has the link to the full guide

#### Scenario: Unknown address of the guide
- **WHEN** a developer opens an address under `/guide/` that does not exist
- **THEN** the first section of the guide shows

### Requirement: Each section has a film
Each section SHALL show a film without sound, with the controls of the browser and a button for each chapter. The film
starts by itself, except on a device that asks for less motion.

#### Scenario: Film starts
- **WHEN** a developer opens a section
- **THEN** its film plays without sound

#### Scenario: Device with less motion
- **WHEN** the device asks for less motion and a developer opens a section
- **THEN** the film does not play until the developer starts it or presses a chapter

#### Scenario: Chapter of a film
- **WHEN** a developer presses a chapter
- **THEN** the film plays from the beginning of this chapter

### Requirement: The guide explains a finding part by part
The section "Work with findings" SHALL show an example of a finding. Each part of it has an explanation.

#### Scenario: Part of a finding
- **WHEN** a developer presses the severity, the text, the code or the button of the example
- **THEN** the explanation of this part shows

### Requirement: The guide helps to prepare a repository
The section "Set up your repository" SHALL show a checklist and an example of `AGENTS.md` to copy.

#### Scenario: Checklist
- **WHEN** a developer marks a task of the checklist
- **THEN** only this task is marked

#### Scenario: Copy of a file
- **WHEN** a developer presses "Copy" at a file
- **THEN** the clipboard holds the file, and the button shows "Copied" for 2 seconds

#### Scenario: Copy is not possible
- **WHEN** the browser refuses the clipboard, for example without HTTPS, and a developer presses "Copy"
- **THEN** the button shows "Select and copy"

### Requirement: The guide makes the file with the settings
The section "Settings" SHALL make a `.pr-review.json` that holds only the values that the developer chose. A list in it
keeps the usual values of the product, because it replaces the usual list.

#### Scenario: Usual settings need no file
- **WHEN** a developer has chosen no value
- **THEN** the page shows "You use the usual settings. You need no file." and nothing can be copied

#### Scenario: File with the chosen settings
- **WHEN** a developer chooses German and leaves out `src/generated/`
- **THEN** the file holds the language, and `diff_ignore` with the usual files and `src/generated/*`, and nothing else

#### Scenario: Team leads changed a usual value
- **WHEN** the team leads chose Russian for all repositories and a developer chooses English
- **THEN** the file holds English

### Requirement: The guide answers a problem
The section "Something is wrong?" SHALL list the signs of a problem and give one action for each of them.

#### Scenario: Answer to a problem
- **WHEN** a developer presses "The review failed"
- **THEN** the page shows "Tell your team lead" with the reason

### Requirement: The guide works on every device
The guide SHALL show every section without a horizontal scroll on a screen that is 390 pixels wide. It has the themes of
the interface.

#### Scenario: Guide on a phone
- **WHEN** a developer opens a section on a screen that is 390 pixels wide
- **THEN** all of it fits into the width

#### Scenario: Theme of the guide
- **WHEN** a developer presses "Change theme"
- **THEN** the theme changes at once, and the browser keeps the choice
