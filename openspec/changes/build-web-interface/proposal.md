# Proposal

## Why

The product needs a web interface for team leads in the look of their Stitch design, because the server alone offers
its queue, settings and records only through calls of the API. Team leads also want to see how much of the Claude
subscription the bot uses. [desc][Q2][Q4]

## What Changes

- A web interface in `apps/web/` with sign-in, overview, queue, reviews with details, open pull requests, repositories
  with their rules, common settings, log and accounts. It follows the approved screens. [Q2][Q3][Q11]
- A new section shows the limits of the Claude subscription: the 5-hour window and the week, each with the used
  percentage and the time of the reset. The used percentage of every week is kept as a history. [Q4][Q9]
- The server saves the tokens of each review. The interface shows them for a review and as a sum for a period, without
  a price. [Q10]
- While a limit is used up, the pull requests wait in the queue. The bot goes on by itself after the reset. [Q14]
- A reaction on the pull request shows the state of its review: eyes while it waits in the queue, a rocket while it
  runs. [Q15][Q17][Q19]
- When a review waits for the limit, a comment and the commit status say so with the sign ⏳ and the time at which the
  bot goes on. [Q16][Q18]
- The interface is in English, has a dark and a light theme and works on a phone. [Q5][Q6][Q7]
- Every section has a skeleton while it loads, a text when it is empty and a button "Try again" after an error. [Q12]
- Cancelling a review, turning a repository off and blocking an account ask for a confirmation. [Q13]
- End-to-end tests in a browser run against the real server with an empty test database. [Q8]

### Out of scope

- The share of accepted findings, the export to CSV and one button that repeats all failed reviews. [Q4]
- A price of the tokens. [Q10]

## Capabilities

### New Capabilities

- `web-app`: the frame of the interface: sign-in, navigation, themes, phone layout, loading, empty and error states,
  confirmations. [Q3][Q5][Q6][Q7][Q12][Q13]
- `review-pages`: overview, queue, reviews, one review and open pull requests with their actions. [Q3][Q11]
- `management-pages`: repositories, rules, common settings, log and accounts with their actions. [Q3][Q11]
- `subscription-limits`: the reading, the history and the display of the limits, and the wait of the queue for a reset.
  [Q4][Q9][Q14]
- `review-tokens`: the tokens of each review and their sums. [Q10]
- `review-signals`: the reactions and the notice about a delay on the pull request. [Q15][Q16][Q18][Q19]

### Modified Capabilities

- `review-status`: the status is also `pending` while a review waits for the reset of a limit, with a text that names
  the time. [Q16][Q18]
- `review-queue`: "Move to front" goes before earlier requests, and a refusal because of a used-up limit is no failed
  attempt. This capability comes from `productize-review-platform`. [Q11][Q14]
- `user-access`: the files of the interface open without a sign-in, because the sign-in page is one of them. They hold
  no data. This capability comes from `productize-review-platform`. [Q3][Q20]

## Impact

- `apps/web/` gets the frontend; the installation serves it together with the API. [Q2]
- `apps/api/` gets the data about limits and tokens and the wait of the queue. [Q4][Q10][Q14]
- `auto-review/` reports the tokens and the limits of a run and sets the reactions at the new times. [Q10][Q15]
- The GitHub App writes and deletes one more kind of comment and deletes its own reactions. [Q17][Q18]

## Assumptions & Open Questions

- This change is implemented after `productize-review-platform`, because it builds on its API, queue and accounts.
  [assumption]
- The 5-hour window and the week both stop the queue when they are used up. A review that a team lead asked for waits
  too. [assumption]
- An attempt that fails because a limit is used up does not count as one of the three attempts. The review goes back
  into the queue and keeps its place. [assumption]
- The bot removes the rocket when the review ends, whatever the result is, and removes the eyes when a waiting review
  is cancelled. [assumption]
- The bot deletes the comment about the delay when the review starts or is cancelled. [assumption]
- The limits belong to the whole subscription, so other work with the same subscription counts too. The history starts
  with the first review after the installation and is kept without a time limit. [assumption]
- The percentages are as new as the last review, because the bot gets them from its own runs. [assumption]
- The queue refreshes every 5 seconds, the other sections when they are opened. [assumption]
- Times are shown in UTC, as on the screens. [assumption]
- The first theme is the one of the device; the browser remembers the choice of the team lead. [assumption]
- While a limit is used up, the bot asks the model once an hour whether it works again. So a bigger subscription or a
  missing reset time does not hold the queue for days. [assumption]
- "Move to front" puts the review before all other waiting reviews. A plain request goes behind the earlier requests, as
  the server does today. [assumption]
- The tokens of a review are all tokens of all its attempts, the ones from the cache included. [assumption]
- A review that waits for the limit shows ⏳ in the status also when its commit has an earlier verdict. [assumption]
- An open page of the interface counts as use, so its session does not end. [assumption]
- When the model refuses a review because of a limit, this limit counts as 100% used, whatever the last report said.
  [assumption]
- Lists in the settings have one entry on each line, because a regular expression can hold a comma. [assumption]
- The overview opens with the last 7 days. The chart of the weeks shows all weeks and scrolls when
  there are more than 8 of them. [assumption]
- The name on the screens is "PR-Agent Ops", as in the design system. [assumption]
