"""The emails the app sends. Plain text, no tracking, no remote images."""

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


def contact_message(to: str, name: str, email: str, subject: str, body: str) -> MailMessage:
    """A message sent through the contact form, for whoever runs the site."""
    return MailMessage(
        to=to,
        subject=f"[Sanket contact] {subject}",
        body=f"From: {name} <{email}>\n\n{body}",
        reply_to=email,
    )
