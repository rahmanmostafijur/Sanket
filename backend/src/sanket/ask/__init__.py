"""Ask Sanket: answering questions about jobs with a language model that calls tools.

The model never sees the database. It asks for `search_jobs`, `get_job` or `get_my_matches`, the
tools run the app's own search and matching code, and what comes back is the only source of job
facts in an answer (`sanket.ask.chat` checks the links in it). Nothing about a conversation is
stored: the client sends the earlier messages with each question.
"""
