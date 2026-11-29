"""Comparing skills by meaning rather than by spelling.

`skill_key` maps a skill to the key two spellings of it share: case, spacing and a few common
aliases are ignored (`JS` and `JavaScript`, `Postgres` and `PostgreSQL`, `Node` and `Node.js`).
`skills_in_text` finds which of a list of skills a free text mentions, with the same aliases,
as whole words (so `Java` is not found inside `JavaScript`, and `C++` is found).

The alias table is deliberately small: it holds spellings that are the same thing and that
people really use for each other. Add to it when a real pair turns up; do not guess.
"""

import re
from collections.abc import Iterable, Sequence
from functools import lru_cache

# canonical key -> other spellings of the same skill. All keys and values are in key form
# (casefolded, single spaces), and no spelling appears under two canonical skills.
ALIASES: dict[str, tuple[str, ...]] = {
    "javascript": ("js", "ecmascript"),
    "typescript": ("ts",),
    "postgresql": ("postgres", "psql", "postgre sql"),
    "node.js": ("node", "nodejs", "node js"),
    "react": ("react.js", "reactjs", "react js"),
    "vue": ("vue.js", "vuejs", "vue js"),
    "next.js": ("nextjs", "next js"),
    "angular": ("angularjs", "angular.js"),
    "golang": ("go", "go lang"),
    "c#": ("csharp", "c sharp"),
    ".net": ("dotnet", "dot net", ".net core"),
    "kubernetes": ("k8s",),
    "amazon web services": ("aws",),
    "google cloud platform": ("gcp", "google cloud"),
    "mongodb": ("mongo", "mongo db"),
    "elasticsearch": ("elastic search",),
    "rest api": ("rest apis", "restful api", "restful apis", "rest"),
    "ci/cd": ("cicd", "ci cd", "ci-cd"),
    "html": ("html5",),
    "css": ("css3",),
    "tailwind css": ("tailwind", "tailwindcss"),
    "machine learning": ("ml",),
    "scikit-learn": ("sklearn", "scikit learn"),
    "sql server": ("mssql", "ms sql", "microsoft sql server"),
    "docker compose": ("docker-compose",),
    "github actions": ("gh actions",),
}

# Spellings that are ordinary words in a posting and would match everywhere ("rest", "go",
# "node"): they count when a skill is *listed* (extracted skills, a profile's skill), never
# when a text is *searched*.
_NOT_SEARCHED_IN_TEXT = frozenset({"go", "rest", "node", "ml", "ts"})
_MIN_SEARCHED_LETTERS = 3
_BOUNDARY = r"[\w+#]"

_CANONICAL: dict[str, str] = {
    alias: canonical for canonical, aliases in ALIASES.items() for alias in aliases
}


def _plain(skill: str) -> str:
    return " ".join(skill.split()).casefold()


def skill_key(skill: str) -> str:
    """The key shared by every spelling of `skill` (empty for a blank skill)."""
    plain = _plain(skill)
    return _CANONICAL.get(plain, plain)


def skill_keys(skills: Iterable[str]) -> set[str]:
    return {key for key in (skill_key(skill) for skill in skills) if key}


def spellings(skill: str) -> tuple[str, ...]:
    """Every spelling that may be searched for in a text to find `skill`, most specific first."""
    key = skill_key(skill)
    if not key:
        return ()
    options = (key, *ALIASES.get(key, ()))
    return tuple(
        option
        for option in options
        if option not in _NOT_SEARCHED_IN_TEXT
        and (len(option) >= _MIN_SEARCHED_LETTERS or not option.isalpha() or option == "js")
    )


def listed_spellings(skill: str) -> tuple[str, ...]:
    """Every spelling a *list of skills* may use for `skill`, ordinary words included (a list
    entry is a skill by itself, unlike a word in a sentence)."""
    key = skill_key(skill)
    if not key:
        return ()
    return (key, *ALIASES.get(key, ()))


@lru_cache(maxsize=2048)
def _pattern_for(skill: str) -> re.Pattern[str] | None:
    options = spellings(skill)
    if not options:
        return None
    body = "|".join(re.escape(option).replace(r"\ ", r"\s+") for option in options)
    return re.compile(rf"(?<!{_BOUNDARY})(?:{body})(?!{_BOUNDARY})")


def skills_in_text(skills: Sequence[str], text: str) -> set[str]:
    """The keys of those `skills` that `text` mentions (whole words, any listed spelling)."""
    if not text:
        return set()
    folded = text.casefold()
    found: set[str] = set()
    for skill in skills:
        pattern = _pattern_for(skill)
        if pattern is not None and pattern.search(folded):
            found.add(skill_key(skill))
    return found


def sql_patterns(skill: str) -> list[str]:
    """POSIX regular expressions (PostgreSQL `~`) for the spellings of `skill`, whole words
    only, for pre-selecting jobs in the database. A superset is fine: the scorer decides."""
    boundary = "[[:alnum:]_+#]"
    return [
        f"(?<!{boundary})"
        + re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", option).replace(" ", "[[:space:]]+")
        + f"(?!{boundary})"
        for option in spellings(skill)
    ]
