# review-tokens Specification

## Purpose

Tells team leads how many tokens of the model each review and each repository uses, without a price.

## Requirements

### Requirement: The tokens of a review are saved
The server SHALL save for each attempt all tokens that the model read and wrote, the ones from the cache included. The
tokens of a review are the sum over its attempts.

#### Scenario: Tokens of one attempt
- **WHEN** the model reports 12,000 input tokens, 8,000 output tokens, 150,000 tokens read from the cache and 42,000
  tokens written to it
- **THEN** the review has 212,000 tokens

#### Scenario: Tokens of two attempts
- **WHEN** the first attempt used 100,000 tokens and failed, and the second one used 212,000 and was published
- **THEN** the review has 312,000 tokens

#### Scenario: Attempt without a report
- **WHEN** an attempt ends before the model reports its tokens, and no other attempt of the review has a report
- **THEN** the review has no number of tokens, which is not the same as 0

### Requirement: The pages show tokens
The interface SHALL show the tokens in the list of reviews, on the page of a review, on the overview and on the
subscription page. It shows no price.

#### Scenario: Form of the numbers
- **WHEN** the numbers are 950, 212,400, 999,700 and 18,430,000 tokens
- **THEN** the interface shows "950", "212K", "1.0M" and "18.4M"

#### Scenario: Unknown tokens
- **WHEN** a review has no number of tokens, for example a review from before this version
- **THEN** the list and the page of the review show "—"

#### Scenario: Tokens of a period
- **WHEN** a team lead opens the overview for 30 days
- **THEN** "Tokens" is the sum over the reviews that were published in these days

#### Scenario: Tokens by repository
- **WHEN** two reviews of one repository with 100,000 and 300,000 tokens and one review of another with 200,000 tokens
  were published in the last 7 days
- **THEN** the subscription page shows 2 reviews, "400K" and "200K" per review for the first, 1 review, "200K" and
  "200K" for the second, and 3 reviews, "600K" and "200K" for "All"

#### Scenario: Only unknown tokens
- **WHEN** no published review of a repository, or of the period, has a number of tokens
- **THEN** the sum and the number per review show "—"

#### Scenario: Average with unknown tokens
- **WHEN** a repository has one published review with 100,000 tokens and one without a number
- **THEN** the subscription page shows 2 reviews, "100K" and "100K" per review
