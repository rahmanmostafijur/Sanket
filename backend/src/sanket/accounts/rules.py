"""What an email address and a password must look like."""

import re

from sanket.accounts.common_passwords import is_common_password

MAX_EMAIL_LENGTH = 254
MIN_PASSWORD_LENGTH = 12
# Long enough for any passphrase or manager-generated password, short enough that hashing an
# oversized input cannot be used to burn CPU.
MAX_PASSWORD_LENGTH = 128

# One "@", a non-empty local part and a dotted domain, no whitespace or control characters. The
# address is not verified by mail, so this only rejects what cannot be an address.
_EMAIL = re.compile(r"^[^\s@\x00-\x1f\x7f]{1,64}@[^\s@\x00-\x1f\x7f.]+(\.[^\s@\x00-\x1f\x7f.]+)+$")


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
