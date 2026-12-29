# Spec Delta

## MODIFIED Requirements

### Requirement: Every review has one state
The server SHALL give each review one of the states `waiting`, `running`, `done`, `failed` or `cancelled`. A review
between two attempts is `waiting`. An attempt that the model refuses because of a used-up limit does not count: it adds
nothing to the number of attempts and brings no pause of 5 minutes.

#### Scenario: Successful review
- **WHEN** a waiting review starts and its result is published on GitHub
- **THEN** its state changes from `waiting` to `running` and then to `done`

#### Scenario: Attempt fails and attempts are left
- **WHEN** the first attempt of a review fails
- **THEN** its state is `waiting`, its number of attempts is 1 and it holds the error of the attempt
- **AND** the next attempt starts not earlier than 5 minutes after the failure

#### Scenario: Last attempt fails
- **WHEN** the third attempt of a review of one commit fails
- **THEN** its state is `failed` and it holds the error of the last attempt

#### Scenario: Nothing to review again
- **WHEN** a review that no team lead asked for starts, and the pull request got only a merge of the base branch since
  its last review
- **THEN** its state is `done` with the note "Only the base branch was merged in"
- **AND** it links to the last review on GitHub

#### Scenario: Requested review after a merge of the base branch
- **WHEN** a team lead asks for a review of a pull request that got only a merge of the base branch since its last review
- **THEN** a new review is published on GitHub and its state is `done`

#### Scenario: Limit refusal is not a failed attempt
- **WHEN** the model refuses the first attempt of a review because a limit of the subscription is used up
- **THEN** its state is `waiting` and its number of attempts is 0
- **AND** the next attempt starts when the limit allows it, without a pause of 5 minutes

### Requirement: The order of the queue is fixed
The server SHALL start reviews that a team lead asked for first, in the order of the requests. It starts all other
reviews in the order in which they came into the queue. A review keeps its place between two attempts. A review that a
team lead moves to the front goes before all others, also before earlier requests.

#### Scenario: Order of arrival
- **WHEN** reviews of two repositories came into the queue one after the other and one place becomes free
- **THEN** the review that came first starts

#### Scenario: Several pull requests from one run of the timer
- **WHEN** one run of the timer finds the pull requests 7 and 3 of a repository
- **THEN** the review of 3 starts before the review of 7

#### Scenario: Requested review goes first
- **WHEN** two reviews wait and a team lead asks for a third one
- **THEN** the third one starts before the two others

#### Scenario: Two requests
- **WHEN** a team lead asks for a review of pull request 9 and then of pull request 4
- **THEN** the review of 9 starts before the review of 4

#### Scenario: Request ends a pause
- **WHEN** a review waits for the end of its quiet time or for its next attempt, a place is free, and a team lead asks
  for a review of the pull request
- **THEN** the review starts without the rest of the pause

#### Scenario: Quiet time does not hold others
- **WHEN** the first review of the queue waits for the end of its quiet time and a place is free
- **THEN** the next review starts

#### Scenario: Moved review goes before requests
- **WHEN** a team lead asked for reviews of the pull requests 9 and 4, and a team lead moves the waiting review of 7 to
  the front
- **THEN** they start in the order 7, 9, 4
