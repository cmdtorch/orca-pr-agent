"""What brings pull requests into the queue without a team lead: the events of GitHub and the timer.

- `webhook`: the route that takes an event, checks and saves it. It does nothing else
- `events`: what an event says, and the worker's part: it handles the saved events
- `sweep`: the timer, which compares the database with GitHub
- `pull_requests`, `repositories`: fetch from the reviewer and save. The API uses them too

An event only says what to look at. The truth is the answer of GitHub to `bridge.py select`, so a late event, a doubled
one or a wrong order of events does no harm.
"""
