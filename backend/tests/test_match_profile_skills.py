"""Matching a profile on its required skills: keyword evidence, ranking, the cap and the fallback."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine

from sanket.api.profile_schemas import matching_status_of
from sanket.matching.loaders import skill_candidates
from sanket.matching.service import match_profile
from sanket.profiles.service import get as get_profile_row
from tests.index_helpers import set_posting_count
from tests.match_helpers import OWNER, add_profile, config, index_all, match_rows
from tests.search_helpers import add_search_job, extraction_data

NOW = datetime(2026, 11, 17, 12, 0, tzinfo=UTC)
RECENT = NOW - timedelta(days=3)
OLD = NOW - timedelta(days=90)
FIVE = ["Python", "PostgreSQL", "FastAPI", "React", "TypeScript"]


def job(engine: Engine, description: str, *, title: str = "Engineer", when=RECENT) -> int:
    return add_search_job(
        engine, title=title, description=f"<p>{description}</p>", published_at=when
    )


def run(engine: Engine, profile_id: int, **overrides):
    return match_profile(profile_id, config(**overrides), now=NOW, db_engine=engine)


def rows_by_job(engine: Engine) -> dict[int, dict]:
    return {row["job_id"]: row for row in match_rows(engine)}


def test_jobs_that_were_never_embedded_or_extracted_are_scored_from_their_text(
    clean_db: Engine,
) -> None:
    full = job(clean_db, "Python, PostgreSQL, FastAPI, React and TypeScript")
    some = job(clean_db, "We use Python and Postgres")
    none = job(clean_db, "Java and Spring")
    profile = add_profile(clean_db, required_skills=FIVE, embed=False)

    summary = run(clean_db, profile.id)

    rows = rows_by_job(clean_db)
    assert summary.created == 2 and set(rows) == {full, some}
    assert none not in rows
    assert rows[full]["components"]["coverage"]["required_matched"] == 5
    assert rows[some]["components"]["coverage"]["required_matched"] == 2
    assert rows[some]["components"]["skills"]["required_missing"] == [
        "FastAPI",
        "React",
        "TypeScript",
    ]
    assert rows[some]["components"]["cosine"]["value"] is None


def test_a_profile_without_an_embedding_is_matched_on_keywords_and_marked_limited(
    clean_db: Engine,
) -> None:
    job(clean_db, "Python developer")
    profile = add_profile(clean_db, required_skills=FIVE, embed=False)
    assert matching_status_of(profile) == "preparing"

    run(clean_db, profile.id)

    after = get_profile_row(OWNER, profile.id, clean_db)
    assert after.matched_content_hash == after.content_hash
    assert after.matched_with_embeddings is False
    assert matching_status_of(after) == "limited"


def test_a_profile_with_an_embedding_is_matched_with_it_and_marked_ready(
    clean_db: Engine,
) -> None:
    job(clean_db, "Python developer")
    index_all(clean_db)
    profile = add_profile(clean_db, required_skills=FIVE)

    run(clean_db, profile.id)

    after = get_profile_row(OWNER, profile.id, clean_db)
    assert after.matched_with_embeddings is True
    assert matching_status_of(after) == "ready"
    [row] = match_rows(clean_db)
    assert row["components"]["cosine"]["value"] is not None


def test_a_profile_without_skills_and_without_an_embedding_is_matched_on_its_titles(
    clean_db: Engine,
) -> None:
    wanted = job(clean_db, "Writes services", title="Backend Engineer")
    job(clean_db, "Python developer")
    profile = add_profile(clean_db, embed=False)

    summary = run(clean_db, profile.id)

    assert summary.skipped is None
    assert [row["job_id"] for row in match_rows(clean_db)] == [wanted]
    after = get_profile_row(OWNER, profile.id, clean_db)
    assert matching_status_of(after) == "limited"  # matched, and refined once embedded


def test_a_profile_that_names_no_skills_and_no_titles_is_not_left_preparing(
    clean_db: Engine,
) -> None:
    job(clean_db, "Writes services", title="Backend Engineer")
    profile = add_profile(clean_db, embed=False, desired_titles=[])

    summary = run(clean_db, profile.id)

    assert summary.skipped is None
    assert match_rows(clean_db) == []
    assert matching_status_of(get_profile_row(OWNER, profile.id, clean_db)) == "limited"


def test_only_the_best_jobs_stay_matched_most_required_skills_first(clean_db: Engine) -> None:
    three = job(clean_db, "Python PostgreSQL FastAPI", title="Three")
    one = job(clean_db, "Python only", title="One")
    two_a = job(clean_db, "Python and Postgres", title="Two a")
    two_b = job(clean_db, "FastAPI and Python", title="Two b")
    profile = add_profile(clean_db, required_skills=FIVE, embed=False)

    run(clean_db, profile.id, max_jobs_per_profile=3)

    rows = rows_by_job(clean_db)
    assert three in rows and two_a in rows and two_b in rows
    assert one not in rows  # the fourth by coverage is cut


def test_a_job_cut_by_the_cap_is_withdrawn_when_better_ones_arrive(clean_db: Engine) -> None:
    weak = job(clean_db, "Python only")
    profile = add_profile(clean_db, required_skills=FIVE, embed=False)
    run(clean_db, profile.id, max_jobs_per_profile=1)
    assert rows_by_job(clean_db)[weak]["status"] == "active"

    strong = job(clean_db, "Python PostgreSQL FastAPI React TypeScript")
    run(clean_db, profile.id, max_jobs_per_profile=1)

    rows = rows_by_job(clean_db)
    assert rows[strong]["status"] == "active" and rows[weak]["status"] == "withdrawn"


def test_aliases_find_the_skill_in_the_text(clean_db: Engine) -> None:
    wanted = job(clean_db, "Experience with Postgres and k8s")
    profile = add_profile(clean_db, required_skills=["PostgreSQL", "Kubernetes"], embed=False)

    run(clean_db, profile.id)

    assert rows_by_job(clean_db)[wanted]["components"]["coverage"]["required_matched"] == 2


def test_a_strict_profile_lists_only_jobs_with_every_required_skill(clean_db: Engine) -> None:
    full = job(clean_db, "Python and PostgreSQL")
    job(clean_db, "Python only")
    profile = add_profile(
        clean_db,
        required_skills=["Python", "PostgreSQL"],
        strict_required_skills=True,
        embed=False,
    )

    run(clean_db, profile.id)

    assert set(rows_by_job(clean_db)) == {full}


def test_jobs_older_than_the_window_are_not_scored(clean_db: Engine) -> None:
    old = job(clean_db, "Python developer", when=OLD)
    fresh = job(clean_db, "Python developer")
    profile = add_profile(clean_db, required_skills=["Python"], embed=False)

    run(clean_db, profile.id)

    assert set(rows_by_job(clean_db)) == {fresh} and old not in rows_by_job(clean_db)


def test_a_job_that_died_is_withdrawn(clean_db: Engine) -> None:
    wanted = job(clean_db, "Python developer")
    profile = add_profile(clean_db, required_skills=["Python"], embed=False)
    run(clean_db, profile.id)
    set_posting_count(clean_db, wanted, 0)

    run(clean_db, profile.id)

    assert rows_by_job(clean_db)[wanted]["status"] == "withdrawn"


def test_running_it_again_changes_nothing(clean_db: Engine) -> None:
    job(clean_db, "Python and PostgreSQL")
    profile = add_profile(clean_db, required_skills=FIVE, embed=False)
    run(clean_db, profile.id)
    before = match_rows(clean_db)

    summary = run(clean_db, profile.id)

    assert (summary.created, summary.updated, summary.withdrawn) == (0, 0, 0)
    assert match_rows(clean_db) == before


def test_the_skill_pre_selection_ranks_by_mentions_and_ignores_old_and_dead_jobs(
    clean_db: Engine,
) -> None:
    many = job(clean_db, "Python PostgreSQL FastAPI")
    few = job(clean_db, "Python")
    job(clean_db, "Python", when=OLD)
    dead = job(clean_db, "Python PostgreSQL")
    set_posting_count(clean_db, dead, 0)
    job(clean_db, "Java only")

    found = skill_candidates(FIVE, NOW - timedelta(days=30), 10, clean_db)

    assert found == [many, few]


def test_the_pre_selection_handles_symbols_in_skill_names(clean_db: Engine) -> None:
    cpp = job(clean_db, "Modern C++ and Node.js")
    job(clean_db, "Plain C and Java")

    found = skill_candidates(["C++", "Node.js"], NOW - timedelta(days=30), 10, clean_db)

    assert found == [cpp]


def test_a_skill_only_the_extraction_lists_is_found_too(clean_db: Engine) -> None:
    listed = add_search_job(
        clean_db,
        title="Engineer",
        description="<p>Build things.</p>",
        extraction=extraction_data(skills=["Postgres", "Rust"]),
        published_at=RECENT,
    )
    profile = add_profile(clean_db, required_skills=["PostgreSQL", "Kubernetes"], embed=False)

    found = skill_candidates(["PostgreSQL"], NOW - timedelta(days=30), 10, clean_db)
    run(clean_db, profile.id)

    assert found == [listed]
    assert rows_by_job(clean_db)[listed]["components"]["coverage"]["required_matched"] == 1
