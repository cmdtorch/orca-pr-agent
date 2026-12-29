# user-access Specification

## Purpose

Lets only team leads with a personal account use the product, and lets each of them manage the accounts.

## Requirements

### Requirement: A team lead signs in with a login and a password
The server SHALL start a session when the login and the password match an active account. The same answer for every
wrong sign-in does not show whether a login exists. Letter case does not count in a login.

#### Scenario: Correct password
- **WHEN** a team lead signs in with a correct login and password
- **THEN** the answer is 200 with the login, and the next requests of the session are accepted

#### Scenario: Letter case of the login
- **WHEN** the account is `anna` and somebody signs in as `Anna` with the correct password
- **THEN** the answer is 200 with the login `anna`

#### Scenario: Wrong password
- **WHEN** somebody signs in with an existing login and a wrong password
- **THEN** the answer is 401 with the text "Wrong login or password"

#### Scenario: Unknown login
- **WHEN** somebody signs in with a login that does not exist
- **THEN** the answer is 401 with the text "Wrong login or password"

#### Scenario: Blocked account
- **WHEN** a team lead with a blocked account signs in with the correct password
- **THEN** the answer is 401 with the text "Wrong login or password"

### Requirement: Guessing a password is slowed down
The server SHALL refuse every sign-in for a login for 15 minutes after 10 wrong passwords for it within 15 minutes.

#### Scenario: Eleventh try
- **WHEN** 10 wrong passwords were sent for a login within 15 minutes and then the correct one is sent
- **THEN** the answer is 429 with the text "Too many attempts. Try again later"

#### Scenario: After the pause
- **WHEN** 15 minutes passed since the tenth wrong password and the correct one is sent
- **THEN** the answer is 200

#### Scenario: Login that does not exist
- **WHEN** 10 passwords were sent for a login that does not exist
- **THEN** the answer to the eleventh is 429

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

### Requirement: Another site cannot act for a team lead
The server SHALL refuse a changing request that another website sends through the browser of a signed-in team lead.

#### Scenario: Request from another site
- **WHEN** a page of another site sends a request to turn a repository off through the browser of a signed-in team lead
- **THEN** the answer is 403 and the repository stays on

### Requirement: A session ends
The server SHALL end a session when the team lead signs out, and after 7 days without a request.

#### Scenario: Sign-out
- **WHEN** a team lead signs out and sends one more request with the same session
- **THEN** the answer is 401

#### Scenario: Unused session
- **WHEN** 7 days and 1 minute passed since the last request of a session
- **THEN** the answer to the next request is 401

#### Scenario: Used session
- **WHEN** a session is 10 days old and its last request was 1 day ago
- **THEN** the next request is accepted

### Requirement: The first account is made on the server
The product SHALL have a command that creates an account on the server. It works without a sign-in.

#### Scenario: First account
- **WHEN** the owner of the server runs the command with a new login and a password of 12 characters
- **THEN** the team lead can sign in with them

#### Scenario: Login exists already
- **WHEN** the command gets a login that exists
- **THEN** it ends with an error that names the login, and the account does not change

#### Scenario: Short password in the command
- **WHEN** the command gets a password of 11 characters
- **THEN** it ends with an error that names the smallest length 12, and no account is created

#### Scenario: No account yet
- **WHEN** the product has no account and somebody signs in
- **THEN** the answer is 401

### Requirement: Every team lead manages the accounts
The server SHALL let every signed-in team lead list, create, block and unblock accounts and set a new password for another
account. All accounts have the same rights. A login has 3 to 32 letters, digits, dots, hyphens or underscores.

#### Scenario: Create an account
- **WHEN** a team lead creates an account with a new login and a password of 12 characters
- **THEN** the answer is 201, and the new team lead can sign in and change settings

#### Scenario: Existing login
- **WHEN** a team lead creates an account whose login differs from an existing one only in letter case
- **THEN** the answer is 409 with the text "This login exists already"

#### Scenario: Wrong login
- **WHEN** a team lead creates an account with the login `ab` or `an na`
- **THEN** the answer is 422 and no account is created

#### Scenario: Short password
- **WHEN** a team lead creates an account with a password of 11 characters
- **THEN** the answer is 422 and no account is created

#### Scenario: Block an account
- **WHEN** a team lead blocks the account of another team lead who is signed in
- **THEN** the next request of the blocked team lead gets the answer 401

#### Scenario: Block the own account
- **WHEN** a team lead blocks the own account
- **THEN** the answer is 409 with the text "You cannot block your own account", and the account stays active

#### Scenario: New password for an account
- **WHEN** a team lead sets a new password for another account
- **THEN** all sessions of that account end and only the new password works

#### Scenario: Short password in a reset
- **WHEN** a team lead sets a new password of 11 characters for another account
- **THEN** the answer is 422, and the earlier password still works

#### Scenario: Reset of the own password
- **WHEN** a team lead sets a new password for the own account without the present password
- **THEN** the answer is 422, and the password does not change

#### Scenario: Unblock an account
- **WHEN** a team lead unblocks a blocked account
- **THEN** the account can sign in with its earlier password

#### Scenario: Unknown account
- **WHEN** a team lead blocks an account that does not exist
- **THEN** the answer is 404

#### Scenario: List of accounts
- **WHEN** a team lead lists the accounts
- **THEN** the answer holds the login, the state and the last sign-in of each account and no password data

### Requirement: A team lead changes the own password
The server SHALL change the password of a signed-in team lead only when the present password is correct.

#### Scenario: Correct present password
- **WHEN** a team lead sends the correct present password and a new one of 12 characters
- **THEN** the new password works, and the other sessions of the account end

#### Scenario: Wrong present password
- **WHEN** a team lead sends a wrong present password
- **THEN** the answer is 422 with the text "The present password is wrong", and the password does not change

#### Scenario: New password is too short
- **WHEN** a team lead sends the correct present password and a new one of 11 characters
- **THEN** the answer is 422, and the password does not change
