"""The queue of reviews: the rows `waiting` and `running` of the table `reviews`.

`changes` puts reviews in and ends them, `dispatch` starts them. Nothing else changes `Review.state`.

Every function works in the transaction of its caller and never commits. The caller commits, and only then sends
messages or answers. A function that raises a `QueueError` has changed nothing.
"""
