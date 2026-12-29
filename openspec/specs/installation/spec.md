# installation Specification

## Purpose

Describes how the owner of a server starts, updates and checks the product as a set of containers behind the server's
own HTTPS proxy.

## Requirements

### Requirement: One command starts the product
The product SHALL start all its parts with one command after the owner filled in the server settings. It needs only
Docker on the server.

#### Scenario: First start
- **WHEN** the owner filled in the settings and runs the start command on a server without earlier data
- **THEN** the health check answers 200 within 2 minutes
- **AND** a sign-in gets the answer 401 until the owner creates the first account

#### Scenario: Start of the server machine
- **WHEN** the server machine starts again
- **THEN** the product runs without a command of the owner

### Requirement: Wrong settings stop the start
The product SHALL NOT start when a required setting is missing or the key file cannot be read. Required are the App ID,
the file of the App's private key, the webhook secret, the database password, the sign-in token of the model and the
public address. The message names the setting and shows no secret value.

#### Scenario: Missing required setting
- **WHEN** one of the required settings is missing and the owner starts the product
- **THEN** the server does not start, and its output names the missing setting

#### Scenario: Model refuses the token
- **WHEN** the model refuses the sign-in token during a review
- **THEN** the attempt fails, and its error says that the model refused the sign-in

#### Scenario: Key file cannot be read
- **WHEN** the file of the App's private key does not exist
- **THEN** the server does not start, and its output names the path of the file

### Requirement: The product listens only locally
The product SHALL listen only on one port of the local address of the server. The database and the queue are not
reachable from outside the set of containers.

#### Scenario: Request from another machine
- **WHEN** another machine connects directly to the port of the product
- **THEN** the connection is refused

#### Scenario: Request through the proxy
- **WHEN** the proxy of the server passes a GitHub event on to the local port
- **THEN** the server answers 202

### Requirement: An update keeps the data
The product SHALL keep accounts, settings, the queue and all records when the owner installs a new version. The new
version changes the structure of the database by itself before it accepts requests.

#### Scenario: Update
- **WHEN** the owner installs a new version over one with an account, a repository rule and a finished review
- **THEN** the account can sign in, the rule is in use and the review can be read

#### Scenario: Change of the database fails
- **WHEN** the change of the database structure fails
- **THEN** the server does not start, its output holds the error, and the database is as before the update

### Requirement: The health of the product can be checked
The server SHALL answer a health check without a sign-in. The answer says for the database, the queue and the review
worker whether each works, and holds no other data.

#### Scenario: Everything works
- **WHEN** all parts work
- **THEN** the answer is 200 with `ok` for the database, the queue and the worker

#### Scenario: Worker does not run
- **WHEN** the review worker gave no sign of life for 2 minutes
- **THEN** the answer is 503 with `failed` for the worker and `ok` for the two other parts

#### Scenario: Database does not answer
- **WHEN** the database does not answer
- **THEN** the answer is 503 with `failed` for the database

### Requirement: An event is not lost in silence
The server SHALL answer 503 to a GitHub event that it cannot save, so that GitHub shows the delivery as failed. The
timer finds the pull request later.

#### Scenario: Event while the database is off
- **WHEN** an event about a new pull request arrives while the database does not answer
- **THEN** the answer is 503
- **AND** the queue holds a waiting review of the pull request at the latest 15 minutes after the database works again
