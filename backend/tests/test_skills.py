"""Skill keys and the text search share one alias table."""

import pytest

from sanket import skills
from sanket.skills import skill_key, skill_keys, skills_in_text, spellings, sql_patterns


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("JS", "JavaScript"),
        ("Postgres", "PostgreSQL"),
        ("postgres", "POSTGRESQL"),
        ("Node", "Node.js"),
        ("NodeJS", "node.js"),
        ("K8s", "Kubernetes"),
        ("Machine   Learning", "machine learning"),
        ("React.js", "react"),
        ("Golang", "Go"),
    ],
)
def test_spellings_of_one_skill_share_a_key(first: str, second: str) -> None:
    assert skill_key(first) == skill_key(second)


def test_different_skills_keep_different_keys() -> None:
    assert skill_key("Java") != skill_key("JavaScript")
    assert skill_key("C") != skill_key("C#")
    assert skill_key("React") != skill_key("React Native")


def test_a_blank_skill_has_an_empty_key_and_is_dropped_from_a_set() -> None:
    assert skill_key("   ") == ""
    assert skill_keys(["Python", " ", "python"]) == {"python"}


def test_the_alias_table_has_no_spelling_under_two_skills() -> None:
    seen: dict[str, str] = {}
    for canonical, aliases in skills.ALIASES.items():
        for alias in (canonical, *aliases):
            assert seen.setdefault(alias, canonical) == canonical, alias


def test_the_text_search_finds_whole_words_and_aliases() -> None:
    text = "Looking for a JS developer. We use Postgres, K8s and C++."

    found = skills_in_text(["JavaScript", "PostgreSQL", "Kubernetes", "C++", "Rust"], text)

    assert found == {"javascript", "postgresql", "kubernetes", "c++"}


def test_java_is_not_found_inside_javascript() -> None:
    assert skills_in_text(["Java"], "Strong JavaScript skills") == set()
    assert skills_in_text(["Java"], "Strong Java skills") == {"java"}


def test_words_that_are_ordinary_english_are_not_searched_for() -> None:
    text = "You will go to the node, then rest"

    assert skills_in_text(["Go", "Node", "REST"], text) == set()
    assert spellings("Go") == ("golang", "go lang")


def test_a_multi_word_skill_matches_across_spacing_and_case() -> None:
    assert skills_in_text(["Machine Learning"], "applied MACHINE\n learning") == {
        "machine learning"
    }


def test_the_text_search_of_an_empty_text_finds_nothing() -> None:
    assert skills_in_text(["Python"], "") == set()


def test_sql_patterns_are_escaped_whole_word_patterns() -> None:
    assert sql_patterns("C++") == ["(?<![[:alnum:]_+#])c\\+\\+(?![[:alnum:]_+#])"]
    assert sql_patterns("   ") == []
