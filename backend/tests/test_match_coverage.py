"""Required-skill coverage: it ranks first, partial matches are listed, strict restores all-or-nothing."""

import json

import pytest

from sanket.matching.score import score_job_for_profile
from tests.match_helpers import config, job_view, profile_view

FIVE = ("Python", "PostgreSQL", "Kubernetes", "Go", "Rust")


def score(job: dict | None = None, profile: dict | None = None, cosine: float | None = 0.5):
    return score_job_for_profile(
        job_view(**(job or {})), profile_view(**(profile or {})), cosine, config()
    )


def test_a_job_with_some_of_the_required_skills_is_listed_with_its_coverage() -> None:
    result = score(profile={"required_skills": FIVE})

    assert result.components["filters"]["required_skills"] == "pass"
    assert result.is_match is True
    assert (result.required_matched, result.required_total) == (2, 5)
    assert result.components["coverage"] == {
        "required_matched": 2,
        "required_total": 5,
        "strict": False,
    }
    assert result.components["skills"]["required_missing"] == ["Kubernetes", "Go", "Rust"]


def test_a_job_with_none_of_the_required_skills_is_left_out() -> None:
    result = score(
        job={"skills": ("Java",), "text": "Java backend"},
        profile={"required_skills": FIVE},
        cosine=1.0,
    )

    assert result.components["filters"]["required_skills"] == "fail"
    assert result.passed_filters is False
    assert result.is_match is False
    assert result.required_matched == 0


def test_a_job_with_no_skills_and_no_text_is_left_out_when_skills_are_required() -> None:
    result = score(
        job={"skills": (), "text": ""}, profile={"required_skills": ("Python",)}, cosine=1.0
    )

    assert result.is_match is False


def test_coverage_decides_the_rank_before_the_score() -> None:
    profile = {"required_skills": ("Python", "PostgreSQL", "Kubernetes")}
    three = score(
        job={"skills": ("Python", "PostgreSQL", "Kubernetes")}, profile=profile, cosine=0.5
    )
    two = score(job={"skills": ("Python", "PostgreSQL")}, profile=profile, cosine=1.0)

    assert two.score > three.score  # the semantic score is higher for the job with fewer skills
    ranked = sorted([two, three], key=lambda r: (-r.required_matched, -r.score))
    assert ranked == [three, two]


def test_a_strict_profile_needs_every_required_skill() -> None:
    profile = {
        "required_skills": ("Python", "PostgreSQL", "Kubernetes"),
        "strict_required_skills": True,
    }

    partial = score(profile=profile, cosine=1.0)
    full = score(
        job={"skills": ("Python", "PostgreSQL", "Kubernetes")}, profile=profile, cosine=1.0
    )

    assert partial.components["filters"]["required_skills"] == "fail"
    assert partial.is_match is False
    assert full.is_match is True and full.components["coverage"]["strict"] is True


def test_required_skills_match_through_aliases_and_case() -> None:
    result = score(
        job={"skills": ("postgres", "JS")},
        profile={"required_skills": ("PostgreSQL", "JavaScript", "Python")},
    )

    assert result.required_matched == 2
    assert result.components["skills"]["required_hits"] == ["PostgreSQL", "JavaScript"]


def test_two_spellings_of_one_required_skill_count_once() -> None:
    result = score(
        job={"skills": ("JavaScript",)},
        profile={"required_skills": ("JS", "JavaScript", "Python")},
    )

    assert (result.required_matched, result.required_total) == (1, 2)


def test_required_skills_are_found_in_the_text_too() -> None:
    result = score(
        job={"skills": (), "text": "Senior engineer. You know Node.js and k8s well."},
        profile={"required_skills": ("Node", "Kubernetes", "Rust")},
    )

    assert result.components["skills"]["required_hits"] == ["Node", "Kubernetes"]


def test_a_skill_the_text_mentions_counts_even_when_the_extraction_listed_none() -> None:
    result = score(
        job={"skills": (), "text": "We use Postgres and TypeScript every day"},
        profile={"preferred_skills": ("PostgreSQL", "TypeScript", "Rust")},
    )

    assert result.components["skills"]["preferred_hits"] == ["PostgreSQL", "TypeScript"]
    assert result.components["skills"]["part"] == pytest.approx(2 / 3)


def test_without_an_embedding_the_cosine_part_is_left_out() -> None:
    result = score(
        profile={"preferred_skills": ("Python",), "desired_titles": ("Backend Engineer",)},
        cosine=None,
    )

    assert result.components["cosine"]["part"] is None
    assert result.components["cosine"]["value"] is None
    assert result.score == pytest.approx(1.0)  # skills 1.0 and title 1.0 are all that apply


def test_required_skills_select_the_job_whatever_the_cosine_or_the_default_threshold() -> None:
    result = score(profile={"required_skills": ("Python",)}, cosine=0.1)

    assert result.score < 0.55  # below the default threshold, which does not apply here
    assert result.is_match is True
    assert result.components["threshold"] == 0.0


def test_a_profile_threshold_still_applies_with_required_skills() -> None:
    result = score(profile={"required_skills": ("Python",), "min_score_override": 0.95}, cosine=0.8)

    assert result.passed_filters is True
    assert result.is_match is False


def test_a_failing_filter_still_leaves_a_job_out_whatever_its_coverage() -> None:
    result = score(
        job={"seniority": "junior"},
        profile={"required_skills": ("Python",), "seniorities": frozenset({"senior"})},
        cosine=1.0,
    )

    assert result.required_matched == 1
    assert result.is_match is False


def test_the_coverage_components_are_plain_json() -> None:
    result = score(profile={"required_skills": FIVE})

    assert json.loads(json.dumps(result.components)) == result.components
