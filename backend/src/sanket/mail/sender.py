"""Sending email through any SMTP server, configured only through the environment.

`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and `MAIL_FROM` describe the server; no
provider is assumed. With a user the connection is encrypted (STARTTLS, or TLS from the start
on port 465) before the password is sent; without one it is plain, which is what a local mail
catcher such as Mailpit expects. Without `SMTP_HOST` nothing can be sent: `UnconfiguredMailer`
says so in the log and drops the message.

Sending blocks, so callers run it in a background task, never inside a request. A failure is
logged without the message and never raised to the caller's caller: the user was already
answered.
"""

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from sanket.accounts.rules import is_valid_email
from sanket.config import Settings

logger = logging.getLogger(__name__)

SMTP_TLS_PORT = 465
TIMEOUT_SECONDS = 10


@dataclass(frozen=True)
class MailMessage:
    to: str
    subject: str
    body: str
    # Where a reply goes, when it is not the sender (the person who wrote a contact message).
    reply_to: str | None = None


class Mailer(Protocol):
    def send(self, message: MailMessage) -> None: ...


@dataclass(frozen=True)
class SmtpServer:
    host: str
    port: int
    sender: str
    user: str | None = None
    password: str | None = None


def _mime(message: MailMessage, sender: str) -> EmailMessage:
    """The message, built only through the EmailMessage API: it refuses a header value that
    holds a line break, so nothing in a subject or an address can add a header."""
    mime = EmailMessage()
    mime["From"] = sender
    mime["To"] = message.to
    mime["Subject"] = message.subject
    if message.reply_to and is_valid_email(message.reply_to):
        mime["Reply-To"] = message.reply_to
    elif message.reply_to:
        logger.warning("An email was sent without Reply-To: the address is not valid")
    mime.set_content(message.body)
    return mime


class SmtpMailer:
    def __init__(self, server: SmtpServer) -> None:
        self._server = server

    def send(self, message: MailMessage) -> None:
        """Send the message; any failure is logged (never with the message) and swallowed.

        The one recipient must be a valid address, checked here again whatever the caller did:
        an account stored before the address rules were strict must not send its mail to
        anyone else. Such a message is dropped and logged (never with the address)."""
        server = self._server
        if not is_valid_email(message.to):
            logger.warning("An email was not sent: the recipient address is not valid")
            return
        try:
            mime = _mime(message, server.sender)
            with self._connect() as connection:
                if server.user is not None:
                    connection.login(server.user, server.password or "")
                # The envelope names exactly the one address, whatever the To header parses to.
                connection.send_message(mime, to_addrs=[message.to])
        except (OSError, smtplib.SMTPException, ValueError):
            logger.exception("Sending an email through %s:%d failed", server.host, server.port)

    def _connect(self) -> smtplib.SMTP:
        server = self._server
        if server.port == SMTP_TLS_PORT:
            return smtplib.SMTP_SSL(
                server.host,
                server.port,
                timeout=TIMEOUT_SECONDS,
                context=ssl.create_default_context(),
            )
        connection = smtplib.SMTP(server.host, server.port, timeout=TIMEOUT_SECONDS)
        if server.user is not None:
            connection.starttls(context=ssl.create_default_context())
        return connection


class UnconfiguredMailer:
    """Used without SMTP_HOST. Outside production it logs the message body so a developer can
    follow a link; in production the body (which holds a secret link) is never logged."""

    def __init__(self, *, log_body: bool) -> None:
        self._log_body = log_body

    def send(self, message: MailMessage) -> None:
        if self._log_body:
            logger.warning(
                "SMTP_HOST is not set: email not sent. Subject: %s\n%s",
                message.subject,
                message.body,
            )
        else:
            logger.warning("SMTP_HOST is not set: an email was not sent (%s)", message.subject)


def mailer_from_settings(config: Settings) -> Mailer:
    if config.smtp_host is None or config.mail_from is None:
        return UnconfiguredMailer(log_body=not config.is_production)
    password = config.smtp_password.get_secret_value() if config.smtp_password else None
    return SmtpMailer(
        SmtpServer(
            host=config.smtp_host,
            port=config.smtp_port,
            sender=config.mail_from,
            user=config.smtp_user,
            password=password,
        )
    )
