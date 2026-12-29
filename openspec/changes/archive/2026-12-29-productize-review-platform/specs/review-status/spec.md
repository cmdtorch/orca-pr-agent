# Spec Delta

## MODIFIED Requirements

### Requirement: A failed review gives an error status only at the end
The bot SHALL set the status `error` when the third attempt on one commit fails. An earlier failure leaves the status
as it is. A request of a team lead starts the count again.

#### Scenario: First attempt fails
- **WHEN** the first attempt fails after the review started
- **THEN** the status of the commit stays `pending`

#### Scenario: Third attempt fails
- **WHEN** the third attempt on one commit fails
- **THEN** the commit gets the status `error` with the text "The review failed"

#### Scenario: Failure after a request
- **WHEN** two attempts on a commit failed, a team lead asks for the review, and the next attempt fails
- **THEN** the status of the commit stays `pending`
- **AND** two more attempts are left
