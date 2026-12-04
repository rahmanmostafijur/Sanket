"""The SMTP mailer sends to exactly one validated address, and builds the message through the
EmailMessage API."""

import logging
import smtplib
from typing import Any, ClassVar, Self

import pytest

from sanket.mail import sender
from sanket.mail.sender import MailMessage, SmtpMailer, SmtpServer

BAD_RECIPIENTS = [
    "x,victim@gmail.com",
    "a;b@example.com",
    '"a b"@example.com',
    "victim@example.com\nBcc: other@example.com",
    "a\r\nb@example.com",
    "a@example.com,victim@gmail.com",
    "Ada <ada@example.com>",
    "=?utf-8?q?a=2Cvictim?=@example.com",
    "=?utf-8?q?a=3Cvictim=40gmail.com=3E?=@example.com",
    "",
]
# Addresses the first line of defence would let through if it were wrong: what the header
# reads back as is checked once more, on the built message.
SNEAKY = [
    "x,victim@gmail.com",
    "a;b@example.com",
    "=?utf-8?q?a=2Cvictim?=@example.com",
    "=?utf-8?q?a=3Cvictim=40gmail.com=3E?=@example.com",
    "Ada <victim@example.com>",
    "a@example.com, b@example.com",
]


class _FakeSmtp:
    instances: ClassVar[list["_FakeSmtp"]] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.sent: list[tuple[Any, dict[str, Any]]] = []
        _FakeSmtp.instances.append(self)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def send_message(self, message: Any, **kwargs: Any) -> None:
        self.sent.append((message, kwargs))


@pytest.fixture
def fake_smtp(monkeypatch: pytest.MonkeyPatch) -> type[_FakeSmtp]:
    _FakeSmtp.instances = []
    monkeypatch.setattr(sender.smtplib, "SMTP", _FakeSmtp)
    return _FakeSmtp


def _mailer() -> SmtpMailer:
    return SmtpMailer(SmtpServer(host="mail.test", port=25, sender="no-reply@sanket.test"))


def test_an_ordinary_message_is_sent_to_exactly_one_recipient(fake_smtp: type[_FakeSmtp]) -> None:
    _mailer().send(
        MailMessage(to="ada@example.com", subject="Hi", body="Body", reply_to="b@example.com")
    )

    [(message, kwargs)] = fake_smtp.instances[0].sent
    assert kwargs["to_addrs"] == ["ada@example.com"]
    assert message["To"] == "ada@example.com"
    assert message["Reply-To"] == "b@example.com"
    assert message.get_all("To") == ["ada@example.com"]


@pytest.mark.parametrize("recipient", BAD_RECIPIENTS)
def test_a_stored_address_that_is_not_valid_receives_nothing(
    fake_smtp: type[_FakeSmtp], recipient: str, caplog: pytest.LogCaptureFixture
) -> None:
    # Such an address is refused at sign-up; an account stored before that must not send its
    # mail to anyone else, and must not make the caller fail either.
    _mailer().send(MailMessage(to=recipient, subject="Hi", body="Body"))

    assert fake_smtp.instances == []
    assert "not valid" in caplog.text
    assert "victim" not in caplog.text


@pytest.mark.parametrize("reply_to", ["x,victim@gmail.com", "a;b@example.com", "a\nBcc: x@y.com"])
def test_an_invalid_reply_to_is_left_out_and_the_message_still_goes(
    fake_smtp: type[_FakeSmtp], reply_to: str
) -> None:
    _mailer().send(MailMessage(to="owner@example.com", subject="Hi", body="B", reply_to=reply_to))

    [(message, kwargs)] = fake_smtp.instances[0].sent
    assert kwargs["to_addrs"] == ["owner@example.com"]
    assert message["Reply-To"] is None
    assert message.get_all("Bcc") is None


def test_a_line_break_in_the_subject_cannot_add_a_header(fake_smtp: type[_FakeSmtp]) -> None:
    # The EmailMessage API refuses it; the failure is logged and nothing is sent.
    _mailer().send(MailMessage(to="ada@example.com", subject="Hi\nBcc: x@y.com", body="Body"))

    assert all(not instance.sent for instance in fake_smtp.instances)


def test_a_plus_tagged_address_is_sent_to_exactly_that_address(fake_smtp: type[_FakeSmtp]) -> None:
    _mailer().send(MailMessage(to="ada+tag@example.com", subject="Hi", body="Body"))

    [(message, kwargs)] = fake_smtp.instances[0].sent
    assert kwargs["to_addrs"] == ["ada+tag@example.com"]
    assert message.get_all("To") == ["ada+tag@example.com"]


@pytest.mark.parametrize("recipient", SNEAKY)
def test_the_built_message_is_read_back_and_not_sent_when_to_names_more_than_the_recipient(
    fake_smtp: type[_FakeSmtp], monkeypatch: pytest.MonkeyPatch, recipient: str
) -> None:
    monkeypatch.setattr(sender, "is_valid_email", lambda value: True)

    _mailer().send(MailMessage(to=recipient, subject="Hi", body="Body"))

    assert fake_smtp.instances == []


@pytest.mark.parametrize("reply_to", SNEAKY)
def test_a_reply_to_that_reads_as_more_than_one_address_stops_the_message(
    fake_smtp: type[_FakeSmtp], monkeypatch: pytest.MonkeyPatch, reply_to: str
) -> None:
    monkeypatch.setattr(sender, "is_valid_email", lambda value: True)

    _mailer().send(MailMessage(to="owner@example.com", subject="Hi", body="B", reply_to=reply_to))

    assert fake_smtp.instances == []


def test_a_message_whose_headers_read_back_as_the_one_address_is_sent(
    fake_smtp: type[_FakeSmtp],
) -> None:
    message = MailMessage(
        to="owner@example.com", subject="Hi", body="B", reply_to="a+b@example.com"
    )

    _mailer().send(message)

    [(sent, kwargs)] = fake_smtp.instances[0].sent
    assert kwargs["to_addrs"] == ["owner@example.com"]
    assert sender.names_only_the_recipient(sent, message)


# --- what is logged when sending fails ----------------------------------------------------------

ADDRESS = "ada.lovelace@example.com"


def _refused() -> Exception:
    return smtplib.SMTPRecipientsRefused(
        {ADDRESS: (550, f"5.1.1 <{ADDRESS}> no such user".encode())}
    )


FAILURES = [
    (_refused(), "SMTPRecipientsRefused", "550"),
    (
        smtplib.SMTPResponseException(452, f"mailbox of {ADDRESS} is full".encode()),
        "SMTPResponseException",
        "452",
    ),
    (smtplib.SMTPDataError(554, f"rejected {ADDRESS}".encode()), "SMTPDataError", "554"),
    (
        smtplib.SMTPAuthenticationError(535, b"bad credentials for mailer@example.com"),
        "SMTPAuthenticationError",
        "535",
    ),
    (
        smtplib.SMTPServerDisconnected(f"lost the connection while sending to {ADDRESS}"),
        "SMTPServerDisconnected",
        None,
    ),
    (OSError(f"cannot reach the host of {ADDRESS}"), "OSError", None),
    (RuntimeError(f"unexpected failure for {ADDRESS}"), "RuntimeError", None),
]


class _FailingSmtp(_FakeSmtp):
    failure: ClassVar[Exception] = RuntimeError("unset")

    def send_message(self, message: Any, **kwargs: Any) -> None:
        raise self.failure


@pytest.mark.parametrize(("failure", "class_name", "code"), FAILURES)
def test_a_failed_send_logs_the_class_and_status_code_and_no_address(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    failure: Exception,
    class_name: str,
    code: str | None,
) -> None:
    _FailingSmtp.failure = failure
    monkeypatch.setattr(sender.smtplib, "SMTP", _FailingSmtp)

    with caplog.at_level(logging.DEBUG):
        _mailer().send(
            MailMessage(to=ADDRESS, subject="Reset your password", body="the secret link")
        )

    errors = [record for record in caplog.records if record.levelno >= logging.ERROR]
    assert len(errors) == 1
    logged = errors[0]
    assert class_name in logged.getMessage()
    assert (code is None) or f"SMTP status {code}" in logged.getMessage()
    assert (code is not None) or "status" not in logged.getMessage()
    assert logged.exc_info is None and logged.exc_text is None  # no traceback, which holds the text
    everything = caplog.text + " ".join(str(arg) for arg in logged.args or ())
    for leaked in (
        "ada",
        "lovelace",
        "example.com",
        "mailer@",
        "the secret link",
        "Reset your password",
    ):
        assert leaked not in everything.replace("smtp.test", "")


def test_a_failure_while_logging_in_is_logged_the_same_way_and_swallowed(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    class _LoginFails(_FakeSmtp):
        def login(self, user: str, password: str) -> None:
            raise smtplib.SMTPAuthenticationError(535, b"bad credentials for mailer@example.com")

        def starttls(self, **kwargs: Any) -> None:
            return None

    monkeypatch.setattr(sender.smtplib, "SMTP", _LoginFails)
    mailer = SmtpMailer(
        SmtpServer(
            host="mail.test", port=587, sender="no-reply@sanket.test", user="mailer", password="pw"
        )
    )

    with caplog.at_level(logging.DEBUG):
        mailer.send(MailMessage(to=ADDRESS, subject="Hi", body="Body"))

    assert "SMTPAuthenticationError (SMTP status 535)" in caplog.text
    assert "example.com" not in caplog.text.replace("sanket.test", "")
