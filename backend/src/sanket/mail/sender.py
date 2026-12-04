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

import email
import email.policy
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


def _reply_to_of(message: MailMessage) -> str | None:
    """The Reply-To the message gets: the given one when it is a valid address, else none."""
    return message.reply_to if message.reply_to and is_valid_email(message.reply_to) else None


def _mime(message: MailMessage, sender: str) -> EmailMessage:
    """The message, built only through the EmailMessage API: it refuses a header value that
    holds a line break, so nothing in a subject or an address can add a header."""
    mime = EmailMessage()
    mime["From"] = sender
    mime["To"] = message.to
    mime["Subject"] = message.subject
    reply_to = _reply_to_of(message)
    if reply_to is not None:
        mime["Reply-To"] = reply_to
    elif message.reply_to:
        logger.warning("An email was sent without Reply-To: the address is not valid")
    mime.set_content(message.body)
    return mime


def _header_names_only(parsed: EmailMessage, name: str, address: str) -> bool:
    """The header, as the receiving side will read it, holds one address and it is `address`:
    no second address, no group, no display name."""
    values = parsed.get_all(name)
    if values is None or len(values) != 1:
        return False
    header = parsed[name]
    return (
        len(header.groups) == 1
        and [a.addr_spec for a in header.addresses] == [address]
        and not header.addresses[0].display_name
    )


def names_only_the_recipient(mime: EmailMessage, message: MailMessage) -> bool:
    """Read the built message back the way a mail server and a mail client do, and say whether
    To (and Reply-To) name exactly the validated address. Whatever got through the address rules,
    a header that reads as anything else is not sent."""
    parsed = email.message_from_bytes(mime.as_bytes(), policy=email.policy.default)
    reply_to = _reply_to_of(message)
    if not _header_names_only(parsed, "To", message.to):
        return False
    if reply_to is None:
        return parsed.get_all("Reply-To") is None
    return _header_names_only(parsed, "Reply-To", reply_to)


def _status_codes(error: Exception) -> list[int]:
    """The SMTP status codes the error carries: the server's reply, or one per refused recipient."""
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return sorted({code for code, _ in error.recipients.values()})
    code = getattr(error, "smtp_code", None)
    return [code] if isinstance(code, int) else []


def _log_failure(server: SmtpServer, error: Exception) -> None:
    """Log that sending failed: the error's class and the SMTP status code, nothing else. The
    error's text is left out on purpose, because a refused recipient is quoted in it, and so is
    no traceback, which would carry that text. Nor is the message or any address logged."""
    codes = _status_codes(error)
    status = f" (SMTP status {', '.join(str(code) for code in codes)})" if codes else ""
    logger.error(
        "Sending an email through %s:%d failed: %s%s",
        server.host,
        server.port,
        type(error).__name__,
        status,
    )


class SmtpMailer:
    def __init__(self, server: SmtpServer) -> None:
        self._server = server

    def send(self, message: MailMessage) -> None:
        """Send the message; any failure is logged (class and status code only) and swallowed.

        The one recipient must be a valid address, checked here again whatever the caller did:
        an account stored before the address rules were strict must not send its mail to
        anyone else. Such a message is dropped and logged (never with the address)."""
        server = self._server
        if not is_valid_email(message.to):
            logger.warning("An email was not sent: the recipient address is not valid")
            return
        try:
            mime = _mime(message, server.sender)
            if not names_only_the_recipient(mime, message):
                logger.warning(
                    "An email was not sent: its address headers name more than the recipient"
                )
                return
            with self._connect() as connection:
                if server.user is not None:
                    connection.login(server.user, server.password or "")
                # The envelope names exactly the one address, whatever the To header parses to.
                connection.send_message(mime, to_addrs=[message.to])
        except Exception as error:  # noqa: BLE001 - nothing may reach the caller's caller
            _log_failure(server, error)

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
