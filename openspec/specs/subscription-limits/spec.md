# subscription-limits Specification

## Purpose

Shows how much of the Claude subscription is used, keeps the used share of every week, and lets the queue wait for the
reset when a limit is used up.

## Requirements

### Requirement: The limits are read from the reviews
The server SHALL save the used percentage and the reset time of the 5-hour window and of the week each time the model
reports them during a review. It rounds a percentage down, so 100% means that the limit is used up.

#### Scenario: Limits after a review
- **WHEN** the model reports during a review that 42.9% of the 5-hour window and 63% of the week are used
- **THEN** the limits are 42% and 63% with their reset times and the time of the report

#### Scenario: Review that fails later
- **WHEN** the model reports the limits and the attempt fails after that
- **THEN** the limits are saved

#### Scenario: Run without limits
- **WHEN** a review ends and the model reported no limits
- **THEN** the limits, their time and the result of the review stay as they are without them

### Requirement: The subscription page shows the limits
The interface SHALL show for the 5-hour window and for the week the used percentage, what is left, and the reset time.
It shows how old the data is.

#### Scenario: Present limits
- **WHEN** the last report is 2 minutes old with 42% of the 5-hour window until today 14:00 and 63% of the week until
  Thursday 31 December 09:00
- **THEN** the page shows "42%", "58% left" and "Resets today at 14:00", and "63%", "37% left" and "Resets Thu 31 Dec at
  09:00"
- **AND** it shows "Updated 2 min ago"

#### Scenario: Reset time has passed
- **WHEN** the reset time of the 5-hour window has passed since the last report
- **THEN** the window shows "0%" and "Reset today at 14:00. New data comes with the next review."

#### Scenario: No limit data
- **WHEN** the model has reported no limits yet
- **THEN** the page shows "No limit data yet" and "The limits show up after the first review.", and no other data and no
  "Updated"

#### Scenario: Limit is used up before the first report
- **WHEN** the model refuses the very first review because of a limit and has reported no percentages
- **THEN** the page shows the notice about the used-up limit above "No limit data yet"

#### Scenario: Weekly reset has passed
- **WHEN** the weekly reset time was today at 09:00 and no review reported limits after it
- **THEN** the week shows "0%" and "Reset today at 09:00. New data comes with the next review."
- **AND** the bar of the ended week has its first day in place of "Now", and no bar has "Now"

### Requirement: The used share of every week is kept
The server SHALL keep for every week the highest reported percentage without a time limit. A week begins 7 days before
its reset time. The page shows one bar for each week.

#### Scenario: Two reports in one week
- **WHEN** the model reports 40% and later 63% with the same weekly reset time
- **THEN** the history has one entry for the week with 63%

#### Scenario: New week
- **WHEN** the week with 77% ended and the model reports 5% with the next weekly reset time
- **THEN** the history has 77% for the earlier week and 5% for the present one

#### Scenario: Bars of the weeks
- **WHEN** a team lead opens the page and 8 weeks are saved
- **THEN** each week has a bar with its percentage and its first day; the week whose reset time is still to come has "Now"
  in place of the day

#### Scenario: More than 8 weeks
- **WHEN** 20 weeks are saved
- **THEN** the page shows the last 8 weeks, and the earlier ones come with a scroll inside of the chart

#### Scenario: Week with a used-up limit
- **WHEN** the week of 19 November has 100%
- **THEN** its bar has another colour, and the text under the chart says "In the week of 19 Nov the limit was used up."
- **AND** for two such weeks it says "In the weeks of 19 Nov and 10 Dec the limit was used up."; it does not name the
  present week

#### Scenario: Week without a review
- **WHEN** no review ran in a week
- **THEN** the history has no entry for this week, and the other weeks keep their days

### Requirement: The queue waits for the reset of a limit
The server SHALL start no review while a limit is used up: a window has 100%, or the model refused a review because of a
limit. Requested reviews wait too. After the reset time the queue goes on by itself in its order.

#### Scenario: Limit is used up
- **WHEN** a review ends with the report that 100% of the week is used, and two more reviews wait
- **THEN** its result is published, and no further review starts before the reset time of the week

#### Scenario: Queue goes on after the reset
- **WHEN** the reset time passes and two reviews wait
- **THEN** the first one starts within 30 seconds without an action of a team lead

#### Scenario: Both limits are used up
- **WHEN** 100% of the 5-hour window and 100% of the week are used
- **THEN** the queue waits for the later of the two reset times

#### Scenario: Refused below 100%
- **WHEN** the last report was 98% of the week, and the model then refuses a review because of the weekly limit
- **THEN** the week has 100% on all pages and in the history, and the queue waits for its reset time

#### Scenario: Running review at the limit
- **WHEN** one review reports a used-up limit while another review runs
- **THEN** the other review is not stopped by the server

#### Scenario: Request during the wait
- **WHEN** a team lead asks for a review while a limit is used up
- **THEN** the answer is 202 and the review waits for the reset, before the reviews that nobody asked for

#### Scenario: Restart during the wait
- **WHEN** the server stops and starts again while a limit is used up
- **THEN** no review starts before the reset time

### Requirement: A used-up limit costs no attempt
The server SHALL put a review back into the queue at its earlier place when the model refuses it because of a limit. This
attempt does not count as one of the three, and it stays readable with its error.

#### Scenario: Refused because of a limit
- **WHEN** the model refuses the first attempt of a review because the weekly limit is used up
- **THEN** the review is `waiting` with 0 attempts at its earlier place
- **AND** its page shows the attempt with the error "The limit of the subscription is used up"

#### Scenario: Refused at the third attempt
- **WHEN** a review has 2 failed attempts and the model refuses the next one because of a limit
- **THEN** the review is `waiting` with 2 attempts and not `failed`

#### Scenario: Cancelled at the limit
- **WHEN** a team lead cancels a running review and the model refuses it because of a limit before it stops
- **THEN** the review is `cancelled`

### Requirement: The wait can end early
The server SHALL ask the model once an hour whether it works again while a limit is used up. The queue goes on when it
does.

#### Scenario: Bigger subscription
- **WHEN** the weekly limit is used up for 3 more days, the owner gets a bigger subscription, and the next hourly
  question reports 40%
- **THEN** the queue goes on within 30 seconds after the answer, and the page shows 40%

#### Scenario: Limit is still used up
- **WHEN** the model refuses the hourly question because of the limit
- **THEN** the queue waits on, and no review gets a failed attempt

#### Scenario: Unknown reset time
- **WHEN** the model refuses a review because of a limit and gives no reset time
- **THEN** the queue waits, and goes on after the first hourly question that the model answers

### Requirement: The pages show a used-up limit
The interface SHALL show on the queue and on the subscription page which limit is used up, how many reviews wait and when
the queue goes on.

#### Scenario: Notice on the queue
- **WHEN** the weekly limit is used up until Thursday 31 December 09:00 and 4 reviews wait
- **THEN** the queue shows "The weekly limit of the subscription is used up. 4 reviews wait. The queue goes on by itself
  on Thu 31 Dec at 09:00."
- **AND** each waiting review shows "After the limit resets, Thu 31 Dec at 09:00", and can be moved and cancelled

#### Scenario: Notice on the subscription page
- **WHEN** the 5-hour window is used up until today 14:00 and 1 review waits
- **THEN** the page shows "The 5-hour limit of the subscription is used up. 1 review waits. The queue goes on by itself
  today at 14:00.", and the window shows "100%" and "Used up"

#### Scenario: Notice for both limits
- **WHEN** the 5-hour window is used up until today 14:00 and the week until Thursday 31 December 09:00, and 4 reviews
  wait
- **THEN** the notice is "The 5-hour and the weekly limit of the subscription are used up. 4 reviews wait. The queue goes
  on by itself on Thu 31 Dec at 09:00."

#### Scenario: Notice without a name and a time
- **WHEN** the model refuses a review because of a limit and names neither the limit nor its reset time, and 4 reviews
  wait
- **THEN** the notice is "A limit of the subscription is used up. 4 reviews wait. The queue goes on by itself when the
  limit resets."
- **AND** the two windows keep the percentages of the last report, and each waiting review shows "After the limit resets"

#### Scenario: Notice without waiting reviews
- **WHEN** the weekly limit is used up until Thursday 31 December 09:00 and no review waits
- **THEN** the notice is "The weekly limit of the subscription is used up. No review waits. The queue goes on by itself on
  Thu 31 Dec at 09:00."

#### Scenario: Notice after the reset
- **WHEN** the reset time has passed
- **THEN** both pages show no notice
