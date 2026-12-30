# web-app Specification

## Purpose

Gives team leads one web interface with a sign-in, a navigation between all sections, two themes and a phone layout, and
the same loading, error and confirmation behaviour in every section.

## Requirements

### Requirement: A team lead signs in on a page
The interface SHALL show a sign-in page with the fields "Login" and "Password" and the button "Sign in". A refused
sign-in shows the text of the server on the page. All texts of the interface are in English.

#### Scenario: Sign-in on the page
- **WHEN** a team lead enters a correct login and password and presses "Sign in"
- **THEN** the overview opens and the header shows the login of the team lead

#### Scenario: Wrong password on the page
- **WHEN** somebody enters a wrong password and presses "Sign in"
- **THEN** the page shows "Wrong login or password", the login stays in its field and the password field is empty

#### Scenario: Too many attempts on the page
- **WHEN** the server refuses the sign-in because of 10 wrong passwords
- **THEN** the page shows "Too many attempts. Try again later"

#### Scenario: Empty password
- **WHEN** somebody presses "Sign in" with an empty password
- **THEN** the password field shows "Enter the password" and no sign-in is sent

### Requirement: Every section needs a session
The interface SHALL show the sign-in page in place of a section when there is no valid session. After the sign-in it
opens the page that was wanted. The guide for developers (`developer-guide`) is not a section: everybody can open it.

#### Scenario: Link without a session
- **WHEN** somebody without a session opens the address of one review and then signs in
- **THEN** the sign-in page shows first, and that review opens after the sign-in

#### Scenario: Session ends during the work
- **WHEN** the session has ended and the team lead opens another section
- **THEN** the sign-in page shows and no data of a section stays on the screen

#### Scenario: Open page keeps the session
- **WHEN** a page of the interface stays open for 8 days without an action of the team lead
- **THEN** the session is still valid, because the page refreshes its data

#### Scenario: Sign-out on the page
- **WHEN** a team lead presses "Sign out"
- **THEN** the sign-in page shows, and the browser button "Back" shows no data

### Requirement: The navigation leads to nine sections
The interface SHALL show links to Overview, Queue, Reviews, Pull requests, Repositories, Subscription, Log, Settings and
Accounts on every page after the sign-in. Every section, every review and the rules of every repository have their own
address.

#### Scenario: Open a section
- **WHEN** a team lead presses "Queue" in the navigation
- **THEN** the queue shows and "Queue" is marked as the current section

#### Scenario: Reload of a page
- **WHEN** a team lead reloads the page of one review
- **THEN** the same review shows again

#### Scenario: Unknown address
- **WHEN** a team lead opens an address of the interface that does not exist
- **THEN** the page shows "This page does not exist" and a link to the overview

### Requirement: Every page shows the state of the bot
The interface SHALL show the number of waiting reviews next to "Queue" and the state of the review worker on every page
after the sign-in. The worker is offline when its last sign of life is 2 minutes old or older. The interface refreshes
both at least every 30 seconds.

#### Scenario: Reviews wait
- **WHEN** 4 reviews wait and 2 run
- **THEN** the number 4 stands next to "Queue"

#### Scenario: No review waits
- **WHEN** no review waits
- **THEN** no number stands next to "Queue"

#### Scenario: Worker is online
- **WHEN** the last sign of life of the worker came 6 seconds ago
- **THEN** the state is "Online" with the text "Last sign of life 6 s ago"

#### Scenario: Worker is offline
- **WHEN** the last sign of life of the worker came 5 minutes ago
- **THEN** the state is "Offline" with the text "Last sign of life 5 min ago"

#### Scenario: Worker never started
- **WHEN** the worker has given no sign of life since the installation
- **THEN** the state is "Offline" with the text "No sign of life yet"

### Requirement: The interface has a dark and a light theme
The interface SHALL start in the theme of the device. A button in the header changes the theme, and the browser keeps
the choice.

#### Scenario: First visit
- **WHEN** the device uses a light theme and a team lead opens the interface for the first time
- **THEN** the interface is light

#### Scenario: Change of the theme
- **WHEN** a team lead presses "Change theme" in the dark theme
- **THEN** the interface becomes light at once

#### Scenario: Theme after a reload
- **WHEN** a team lead chose the light theme on a device with a dark theme and opens the interface again
- **THEN** the interface is light

### Requirement: Every section works on a phone
The interface SHALL show every section without a horizontal scroll of the page on a screen that is 390 pixels wide. All
actions of the section stay available.

#### Scenario: Navigation on a phone
- **WHEN** a team lead presses "Menu" on a phone and then "Queue"
- **THEN** the navigation slides in, the queue opens and the navigation closes

#### Scenario: Table on a phone
- **WHEN** a team lead opens the queue on a phone
- **THEN** each waiting review is a block with the name of each value, and its buttons "Move to front" and "Cancel" are
  in the block

### Requirement: Loading is visible
The interface SHALL show grey placeholders in the layout of the section while its first data loads.

#### Scenario: Section loads
- **WHEN** a team lead opens a section and the server has not answered yet
- **THEN** placeholders show in place of the data, and the title of the section is visible
- **AND** neither the text of an empty section nor old data of another section shows

### Requirement: An error offers a new try
The interface SHALL show "The data did not load" with the reason and the button "Try again" when the data of a section
does not load. A failed refresh keeps the data that is on the screen.

#### Scenario: Data does not load
- **WHEN** the server does not answer and a team lead opens a section
- **THEN** the page shows "The data did not load", "The server did not answer. Check the connection and try again." and
  the button "Try again"

#### Scenario: Error text of the server
- **WHEN** the server answers the request of a section with an error text
- **THEN** the page shows "The data did not load", this text and the button "Try again"

#### Scenario: Try again
- **WHEN** a team lead presses "Try again" and the server answers now
- **THEN** the data of the section shows and the error is gone

#### Scenario: Refresh fails
- **WHEN** the queue is on the screen and its next refresh fails
- **THEN** the queue stays on the screen with the message "The data is not up to date" and the button "Try again"

### Requirement: A refused action says why
The interface SHALL show the text of the server, word for word, when it refuses an action, and leave the shown data as
the server has it. A button cannot be pressed again while its action runs.

#### Scenario: Action is refused
- **WHEN** a team lead cancels a review that GitHub has accepted already
- **THEN** the page shows "The review is published already"

#### Scenario: Action without an answer
- **WHEN** the server does not answer an action, or the answer is an error without a text of the server, for example
  from the proxy
- **THEN** the page shows "The server did not answer. Check the connection and try again."

#### Scenario: Two presses
- **WHEN** a team lead presses "Repeat" twice in a row
- **THEN** the server gets one request

### Requirement: Three actions ask for a confirmation
The interface SHALL ask for a confirmation before it cancels a review, turns a repository off or blocks an account. No
other action asks.

#### Scenario: Confirmation is refused
- **WHEN** a team lead presses "Cancel" at a review and then "Keep it" or the key Escape
- **THEN** the question closes, no request is sent and the review stays in the queue

### Requirement: Times are in UTC
The interface SHALL show all times in UTC in the 24-hour form. The header shows the present time with the mark "UTC".
Lists show the day in words, the log and the attempts show seconds, and the queue shows how long ago a review came in.

#### Scenario: Days of a time
- **WHEN** it is 29 December 2026, 12:04 UTC
- **THEN** a time of this day shows as "Today, 11:57", of the day before as "Yesterday, 18:22", of an earlier day of the
  year as "26 Dec, 09:14" and of another year as "26 Dec 2025, 09:14"

#### Scenario: Times with seconds
- **WHEN** a team lead opens the log or the attempts of a review
- **THEN** each time has its day and its seconds, as in "29 Dec, 12:02:11"; the steps of an attempt that was done within
  one day show only "10:48:10"

#### Scenario: Time ago
- **WHEN** reviews came into the queue 30 seconds, 2 minutes, 1 hour and 3 days ago
- **THEN** the queue shows "30 s ago", "2 min ago", "1 h ago" and "3 days ago"

#### Scenario: Time of a reset
- **WHEN** it is Tuesday 29 December, 22:00 UTC
- **THEN** a reset on this day shows as "today at 23:00", on the next day as "tomorrow at 02:00" and later as "Thu 31 Dec
  at 09:00"
- **AND** a reset that has passed shows as "today at 14:00", "yesterday at 14:00" or "Thu 24 Dec at 09:00"

#### Scenario: Device in another time zone
- **WHEN** the device is in the time zone UTC+4 and a review came in at 11:57 UTC
- **THEN** the interface shows 11:57
