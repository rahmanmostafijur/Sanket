"""What an email address and a password must look like."""

import re

from sanket.accounts.common_passwords import is_common_password

MAX_EMAIL_LENGTH = 254
MIN_PASSWORD_LENGTH = 12
# Long enough for any passphrase or manager-generated password, short enough that hashing an
# oversized input cannot be used to burn CPU.
MAX_PASSWORD_LENGTH = 128

# What may not appear anywhere in an address: whitespace, control characters, a second "@", and
# the characters that make a mail header read one address as several or as a display name
# (, ; : < > ( ) [ ] " \). Without them "x,victim@example.com" would send an account's mail to a
# stranger. The address is not verified by mail, so this only rejects what cannot be an address.
_FORBIDDEN = r"\s@\x00-\x1f\x7f,;:<>()\[\]\"\\"
_EMAIL = re.compile(rf"^[^{_FORBIDDEN}]{{1,64}}@[^{_FORBIDDEN}.]+(\.[^{_FORBIDDEN}.]+)+$")


def normalize_email(value: str) -> str:
    return value.strip().lower()


def is_valid_email(value: str) -> bool:
    return len(value) <= MAX_EMAIL_LENGTH and _EMAIL.match(value) is not None


COMMON_PASSWORD = "choose a less common password"


def check_new_password(value: str) -> str:
    """The password policy for a password being set: the length bounds are checked by the field,
    this refuses the very common ones. No composition rules."""
    if is_common_password(value):
        raise ValueError(COMMON_PASSWORD)
    return value
