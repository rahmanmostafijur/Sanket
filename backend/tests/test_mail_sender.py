"""The SMTP mailer sends to exactly the address it was given."""

from typing import Any, ClassVar, Self

import pytest

from sanket.mail import sender
from sanket.mail.sender import MailMessage, SmtpMailer, SmtpServer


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


def test_the_envelope_holds_the_one_address_it_was_given(fake_smtp: type[_FakeSmtp]) -> None:
    # Such an address is refused at sign-up; this is the second line of defence, so a stored
    # address that slipped through still cannot send a copy to anyone else.
    _mailer().send(MailMessage(to="x,victim@gmail.com", subject="Hi", body="Body"))

    [(_, kwargs)] = fake_smtp.instances[0].sent
    assert kwargs["to_addrs"] == ["x,victim@gmail.com"]


def test_an_ordinary_message_is_sent_to_its_recipient(fake_smtp: type[_FakeSmtp]) -> None:
    _mailer().send(
        MailMessage(to="ada@example.com", subject="Hi", body="Body", reply_to="b@example.com")
    )

    [(message, kwargs)] = fake_smtp.instances[0].sent
    assert kwargs["to_addrs"] == ["ada@example.com"]
    assert message["To"] == "ada@example.com"
    assert message["Reply-To"] == "b@example.com"
