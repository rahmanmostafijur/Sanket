"""Exporting and deleting an account's data, and that one account can never touch another's."""

import json
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine

from tests.auth_helpers import API_KEY, bearer
from tests.search_helpers import add_search_job, extraction_data
from tests.test_api_accounts import ADA, BOB, PASSWORD, headers_of, scalar, sign_up
from tests.test_api_profiles import BODY
from tests.test_password_reset import RecordingMailer, make_client
from tests.test_profile_schema import add_match

ADA_PROFILE = {**BODY, "name": "Ada backend"}
BOB_PROFILE = {**BODY, "name": "Bob secret profile"}


def populate(
    client: TestClient, engine: Engine, email: str, profile: dict[str, Any], skill: str
) -> dict[str, str]:
    """An account with a career entry, a matching profile, a match and a saved job."""
    headers = headers_of(sign_up(client, email))
    client.put("/career/personal", json={"full_name": f"Person {email}"}, headers=headers)
    assert client.post("/career/skills", json={"name": skill}, headers=headers).status_code == 201
    profile_id = client.post("/profiles", json=profile, headers=headers).json()["id"]
    job_id = add_search_job(engine, title=f"Job for {email}", extraction=extraction_data())
    add_match(engine, profile_id, job_id)
    assert client.put(f"/saved-jobs/{job_id}", headers=headers).status_code == 200
    return headers


def count(engine: Engine, table: str) -> int:
    return int(scalar(engine, f"select count(*) from {table}"))


# --- export ---------------------------------------------------------------------------------


def test_the_export_holds_everything_stored_about_the_account(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    ada = populate(client, clean_db, ADA, ADA_PROFILE, "Python")

    response = client.get("/account/export", headers=ada)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert "attachment" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"
    exported = json.loads(response.text)
    assert exported["account"]["email"] == ADA
    assert exported["career_profile"]["personal"]["full_name"] == f"Person {ADA}"
    assert [s["name"] for s in exported["career_profile"]["skills"]] == ["Python"]
    assert [p["name"] for p in exported["matching_profiles"]] == ["Ada backend"]
    assert exported["matching_profiles"][0]["criteria"]["required_skills"] == ["Python"]
    assert [m["job_title"] for m in exported["matches"]] == [f"Job for {ADA}"]
    assert [s["job_title"] for s in exported["saved_jobs"]] == [f"Job for {ADA}"]


def test_the_export_leaves_out_what_only_the_system_uses(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    ada = populate(client, clean_db, ADA, ADA_PROFILE, "Python")

    text = client.get("/account/export", headers=ada).text

    stored_hash = scalar(clean_db, "select password_hash from users")
    assert stored_hash not in text and "argon2" not in text and PASSWORD not in text
    assert "embedding" not in text and "content_hash" not in text


def test_one_account_never_exports_another_accounts_data(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    ada = populate(client, clean_db, ADA, ADA_PROFILE, "Python")
    populate(client, clean_db, BOB, BOB_PROFILE, "Cobol")

    text = client.get("/account/export", headers=ada).text

    for secret in (BOB, "Bob secret profile", "Cobol", f"Job for {BOB}", f"Person {BOB}"):
        assert secret not in text


def test_an_empty_account_exports_empty_lists(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    headers = headers_of(sign_up(client))

    exported = client.get("/account/export", headers=headers).json()

    assert exported["matching_profiles"] == [] and exported["matches"] == []
    assert exported["saved_jobs"] == [] and exported["career_profile"]["skills"] == []


def test_the_export_and_the_deletion_need_an_account_credential(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer(), auth_api_keys=f"svc={API_KEY}")
    key = bearer(API_KEY)

    assert client.get("/account/export").status_code == 401
    assert client.request("DELETE", "/account", json={"password": PASSWORD}).status_code == 401
    assert client.get("/account/export", headers=key).status_code == 404
    deleted = client.request("DELETE", "/account", json={"password": PASSWORD}, headers=key)
    assert deleted.status_code == 404


# --- deletion -------------------------------------------------------------------------------


def delete(client: TestClient, headers: dict[str, str], password: str) -> Any:
    return client.request("DELETE", "/account", json={"password": password}, headers=headers)


def test_deleting_removes_the_account_and_every_row_it_owned(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    ada = populate(client, clean_db, ADA, ADA_PROFILE, "Python")
    client.post("/auth/forgot-password", json={"email": ADA})  # leaves a pending reset token
    assert count(clean_db, "profile") == 1 and count(clean_db, "password_reset_token") == 1

    response = delete(client, ada, PASSWORD)

    assert response.status_code == 204
    for table in (
        "users",
        "career_profile",
        "career_skill",
        "career_education",
        "career_experience",
        "career_language",
        "career_certification",
        "career_project",
        "profile",
        "profile_embedding",
        "job_match",
        "saved_job",
        "password_reset_token",
    ):
        assert count(clean_db, table) == 0, table
    assert count(clean_db, "job") == 1  # jobs are shared data, not the account's


def test_the_session_and_the_password_stop_working_after_deletion(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    ada = headers_of(sign_up(client))

    delete(client, ada, PASSWORD)

    assert client.get("/profiles", headers=ada).status_code == 401
    assert client.post("/auth/login", json={"email": ADA, "password": PASSWORD}).status_code == 401


def test_a_wrong_password_deletes_nothing(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    ada = populate(client, clean_db, ADA, ADA_PROFILE, "Python")

    response = delete(client, ada, "not the password at all")

    assert response.status_code == 400
    assert count(clean_db, "users") == 1 and count(clean_db, "profile") == 1


def test_deleting_one_account_leaves_another_untouched(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    ada = populate(client, clean_db, ADA, ADA_PROFILE, "Python")
    bob = populate(client, clean_db, BOB, BOB_PROFILE, "Cobol")

    delete(client, ada, PASSWORD)

    assert scalar(clean_db, "select email from users") == BOB
    names = [p["name"] for p in client.get("/profiles", headers=bob).json()["items"]]
    assert names == ["Bob secret profile"]
    exported = client.get("/account/export", headers=bob).json()
    assert len(exported["matches"]) == 1 and len(exported["saved_jobs"]) == 1


def test_an_account_cannot_be_deleted_with_another_accounts_password(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    ada = headers_of(sign_up(client, ADA, "ada has this long passphrase 1"))
    sign_up(client, BOB, "bob has another passphrase 22")

    response = delete(client, ada, "bob has another passphrase 22")

    assert response.status_code == 400
    assert count(clean_db, "users") == 2


def test_wrong_passwords_are_limited(clean_db: Engine) -> None:
    client = make_client(clean_db, RecordingMailer())
    ada = headers_of(sign_up(client))

    codes = [delete(client, ada, f"wrong password number {n}").status_code for n in range(6)]

    assert codes == [400, 400, 400, 400, 400, 429]
    assert count(clean_db, "users") == 1
