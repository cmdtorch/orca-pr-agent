"""The review worker: one process that starts the reviews of the queue and saves what comes out.

- `commands`: the worker and the scheduler as processes
- `worker`: the loops, the recovery after a restart, and the start of the next reviews
- `run`: one attempt of one review, from the start of the reviewer to its result
- `signals`: the reactions, the comment and the statuses on GitHub about a review that waits, runs or was cancelled
- `bridge`: starts bridge.py and reads its messages; for every part of the server that needs the reviewer
- `records`: what the worker reads and saves, as functions of one transaction
- `broker`, `tasks`: the messages between the processes. `broker.wake_worker` is for the API
"""
