"""The emails the app sends. Plain text, no tracking, no remote images."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sanket.mail.sender import MailMessage


def password_reset_message(to: str, link: str, valid_minutes: int) -> MailMessage:
    return MailMessage(
        to=to,
        subject="Reset your Sanket password",
        body=(
            "Someone asked to reset the password of your Sanket account.\n\n"
            f"To choose a new password, open this link within {valid_minutes} minutes. "
            "It works once.\n\n"
            f"{link}\n\n"
            "If this was not you, ignore this email: your password stays as it is."
        ),
    )


def password_changed_message(to: str) -> MailMessage:
    return MailMessage(
        to=to,
        subject="Your Sanket password was changed",
        body=(
            "The password of your Sanket account was just changed, and every other session "
            "was signed out.\n\n"
            "If you did this, there is nothing to do. If you did not, reset your password "
            "from the sign-in page right away."
        ),
    )


MAX_SUBJECT_TITLE = 90


def _one_line(text: str, limit: int) -> str:
    """The text on one line and no longer than `limit`: a job title goes into a subject, and a
    subject holds no line break."""
    line = " ".join(text.split())
    return line if len(line) <= limit else line[: limit - 1].rstrip() + "…"


def _day(value: date) -> str:
    return f"{value:%b} {value.day}, {value.year}"


def deadline_reminder_message(
    to: str, title: str, company: str, deadline: date, days_left: int, link: str | None
) -> MailMessage:
    """A saved job's application deadline is close. The title, company, deadline and a link, as
    plain text: nothing is tracked."""
    when = "today" if days_left <= 0 else "tomorrow" if days_left == 1 else f"in {days_left} days"
    lines = [
        "A job you saved has an application deadline coming up.",
        "",
        _one_line(title, 200),
        _one_line(company, 200),
        f"Deadline: {_day(deadline)} ({when})",
    ]
    if link:
        lines += ["", link]
    lines += [
        "",
        (
            'You get this because "Remind me before the deadline" is on in your Sanket settings; '
            "turn it off there at any time. If you have applied, set the job to Applied under "
            "My applications and you will not be reminded about it again."
        ),
    ]
    return MailMessage(
        to=to,
        subject=f"Deadline reminder: {_one_line(title, MAX_SUBJECT_TITLE)}",
        body="\n".join(lines),
    )


@dataclass(frozen=True)
class DigestJob:
    title: str
    company: str
    location: str | None
    link: str | None
    # The saved searches the job was found by.
    searches: tuple[str, ...]


def saved_search_digest_message(to: str, jobs: Sequence[DigestJob]) -> MailMessage:
    """New jobs for a person's saved searches: title, company, place, the saved searches that
    found it and a link, as plain text. Nothing is tracked."""
    count = len(jobs)
    lines = ["Jobs that are new since the last email for your saved searches:", ""]
    for job in jobs:
        place = f" ({_one_line(job.location, 100)})" if job.location else ""
        lines.append(f"{_one_line(job.title, 200)} at {_one_line(job.company, 200)}{place}")
        lines.append("Found by: " + ", ".join(_one_line(name, 60) for name in job.searches))
        if job.link:
            lines.append(job.link)
        lines.append("")
    lines.append(
        "You get this because email alerts are on for these searches. Open Discover Jobs in "
        "Sanket, then Saved searches, to turn them off or delete a search."
    )
    noun = "new job" if count == 1 else "new jobs"
    return MailMessage(
        to=to, subject=f"{count} {noun} for your saved searches", body="\n".join(lines)
    )


def contact_message(to: str, name: str, email: str, subject: str, body: str) -> MailMessage:
    """A message sent through the contact form, for whoever runs the site."""
    return MailMessage(
        to=to,
        subject=f"[Sanket contact] {subject}",
        body=f"From: {name} <{email}>\n\n{body}",
        reply_to=email,
    )
