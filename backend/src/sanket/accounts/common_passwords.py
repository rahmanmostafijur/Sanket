"""A small built-in list of very common passwords, and the patterns that make one.

There is no composition rule (no "needs a digit and a symbol"): length is the rule, and this is
the one check on top of it. It runs on the password as typed, never on anything stored, and
needs no external service. It is a floor, not a strength meter: it stops the passwords that
appear at the top of every leaked list, not every weak one.
"""

import re
from itertools import pairwise

# Every entry is at least as long as the minimum password length (shorter ones fail the length
# rule first) and is compared lower-cased.
COMMON_PASSWORDS: frozenset[str] = frozenset(
    {
        "password1234",
        "password12345",
        "password123456",
        "password1234567",
        "passwordpassword",
        "password!234",
        "p@ssw0rd1234",
        "p@ssword1234",
        "passw0rd1234",
        "mypassword123",
        "mypassword1234",
        "thisisapassword",
        "samplepassword",
        "123456789012",
        "1234567890123",
        "12345678901234",
        "123456789123",
        "1234567890qw",
        "123123123123",
        "121212121212",
        "qwertyuiopas",
        "qwertyuiop12",
        "qwertyuiop123",
        "qwertyuiopasdf",
        "qwerty123456",
        "qwertyqwerty",
        "asdfghjkl123",
        "asdfghjklqwe",
        "asdfasdfasdf",
        "zxcvbnm12345",
        "1q2w3e4r5t6y",
        "1q2w3e4r5t6y7u",
        "1qaz2wsx3edc",
        "iloveyou1234",
        "iloveyou12345",
        "iloveyouforever",
        "letmein12345",
        "letmeinletmein",
        "welcome12345",
        "welcome123456",
        "welcome1234567",
        "welcomewelcome",
        "administrator",
        "adminadmin123",
        "admin1234567",
        "changeme1234",
        "changemenow",
        "trustno1trustno1",
        "monkey123456",
        "dragon123456",
        "football1234",
        "baseball1234",
        "superman1234",
        "sunshine1234",
        "princess1234",
        "abcdefghijkl",
        "abcdefg12345",
        "abcd12345678",
        "testtest1234",
        "test12345678",
    }
)

# A password made only of these words (with digits or symbols around them) is as weak as the
# word: "password123456", "Passw0rd!!!!", "letmeinletmein2".
_BASE_WORDS = ("password", "qwerty", "iloveyou", "letmein", "welcome", "admin")
_LOOK_ALIKES = str.maketrans("@$0", "aso")
_NOT_LETTERS = re.compile(r"[^a-z]")
_MAX_REPEATING_UNIT = 4


def _is_repeated_unit(text: str) -> bool:
    """`aaaaaaaaaaaa`, `abababababab`, `123412341234`."""
    for size in range(1, _MAX_REPEATING_UNIT + 1):
        if len(text) % size == 0 and text == text[:size] * (len(text) // size):
            return True
    return False


def _is_run(text: str) -> bool:
    """`abcdefghijkl`, `987654321098`: every character one step from the last."""
    steps = {ord(b) - ord(a) for a, b in pairwise(text)}
    return steps in ({1}, {-1})


def _only_base_words(text: str) -> bool:
    letters = _NOT_LETTERS.sub("", text.translate(_LOOK_ALIKES))
    if not letters:
        return False
    for word in _BASE_WORDS:
        letters = letters.replace(word, "")
    return letters == ""


def is_common_password(password: str) -> bool:
    """Whether `password` is on the list or is a trivial pattern (compared ignoring case)."""
    text = password.strip().casefold()
    return (
        text in COMMON_PASSWORDS
        or _is_repeated_unit(text)
        or _is_run(text)
        or _only_base_words(text)
    )
