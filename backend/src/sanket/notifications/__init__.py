"""Email that Sanket sends on a schedule: deadline reminders and saved-search digests.

Each kind is a function that works out what is due, records it, and sends it, so running it twice
sends nothing the second time. The worker runs them once a day (`sanket.notifications.schedule`),
and `python -m sanket.notifications` runs them by hand. Every email goes to the account's own
address, as plain text with no tracking.
"""
