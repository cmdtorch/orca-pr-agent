# Spec Delta

## MODIFIED Requirements

### Requirement: Everything needs a sign-in
The server SHALL answer 401 to every request without a valid session. The only exceptions are the sign-in, the events
of GitHub, the health check and the files of the web interface, which hold no data of the product.

#### Scenario: Data without a session
- **WHEN** somebody asks for the queue without a session
- **THEN** the answer is 401 and holds no data

#### Scenario: Action without a session
- **WHEN** somebody cancels a review without a session
- **THEN** the answer is 401 and the review goes on

#### Scenario: Interface without a session
- **WHEN** somebody without a session opens the address of any page of the interface
- **THEN** the answer is 200 with the interface, and it holds no repository, no review and no login

#### Scenario: Unknown address of the API
- **WHEN** somebody without a session asks for an address under `/api/` that does not exist
- **THEN** the answer is 401 and not the interface
