"""What an email address and a password must look like."""

import re
import unicodedata

from sanket.accounts.common_passwords import is_common_password

MAX_EMAIL_LENGTH = 254
MAX_LOCAL_LENGTH = 64
MAX_DOMAIN_LENGTH = 253
MAX_LABEL_LENGTH = 63
MIN_TLD_LENGTH = 2
MIN_PASSWORD_LENGTH = 12
# Long enough for any passphrase or manager-generated password, short enough that hashing an
# oversized input cannot be used to burn CPU.
MAX_PASSWORD_LENGTH = 128

# The local part: ASCII letters, digits and . _ + - only, dots between characters (not first,
# last or doubled). Everything a mail header reads as more than one address or as a display name
# (, ; : < > ( ) [ ] " \ and a second "@"), an encoded word (=?...?=), the percent sign (which
# some mail servers still read as a routing "%" to a second domain) and every non-ASCII or
# invisible character is outside it, so "x,victim@example.com" cannot send an account's mail to a
# stranger. Whitespace and control characters (CR and LF among them) are also refused first, by
# Unicode category, whatever else changes here.
_LOCAL_CHARS = "A-Za-z0-9_+-"
_LOCAL = re.compile(f"[{_LOCAL_CHARS}]+(?:[.][{_LOCAL_CHARS}]+)*")
# A domain label: letters, digits and hyphens, not starting or ending with a hyphen.
_LABEL = re.compile(r"[^\W_](?:(?:[^\W_]|-)*[^\W_])?")


def normalize_email(value: str) -> str:
    return value.strip().lower()


def normalize_email_for_lookup(value: str) -> str:
    """The email as sign-in and forgot-password look it up: normalized, and an address longer than
    any account's is replaced by the empty text, which is no account's. The result is only ever
    compared with stored addresses and checked with `is_valid_email`, never stored or sent to."""
    email = normalize_email(value)
    return email if len(email) <= MAX_EMAIL_LENGTH else ""


def _has_unsafe_character(value: str) -> bool:
    """Whitespace, control (CR, LF, NUL, ...), format and other invisible characters."""
    return any(unicodedata.category(char)[0] in "CZ" for char in value)


def _looks_like_domain(domain: str) -> bool:
    if len(domain) > MAX_DOMAIN_LENGTH:
        return False
    labels = domain.split(".")
    if len(labels) < 2 or not all(
        len(label) <= MAX_LABEL_LENGTH and _LABEL.fullmatch(label) for label in labels
    ):
        return False
    top = labels[-1]
    return len(top) >= MIN_TLD_LENGTH and not top.isdigit()


def is_valid_email(value: str) -> bool:
    """One plain `local@domain` address, safe to put in a mail header and an envelope."""
    if len(value) > MAX_EMAIL_LENGTH or _has_unsafe_character(value):
        return False
    local, separator, domain = value.partition("@")
    if not separator or not 1 <= len(local) <= MAX_LOCAL_LENGTH:
        return False
    return _LOCAL.fullmatch(local) is not None and _looks_like_domain(domain)


COMMON_PASSWORD = "choose a less common password"


def check_new_password(value: str) -> str:
    """The password policy for a password being set: the length bounds are checked by the field,
    this refuses the very common ones. No composition rules."""
    if is_common_password(value):
        raise ValueError(COMMON_PASSWORD)
    return value
