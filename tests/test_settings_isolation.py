"""The test session must never take its database from a developer's .env.

`Settings` reads `.env` and `../.env` from the working directory. A dev .env
with a hosted DATABASE_URL once sent `TestFamilyGraph` (which DELETEs and
INSERTs inscriptions) to that database. conftest.py pins DATABASE_URL before
openetruscan is imported; these tests hold that guard in place.
"""

from __future__ import annotations

import os

from openetruscan.core.config import Settings, settings

DECOY = "postgresql://decoy:decoy@decoy.invalid:5432/decoy"


def test_database_url_is_pinned_in_the_environment():
    # An unset DATABASE_URL is what lets a .env value through.
    assert os.environ.get("DATABASE_URL")


def test_dotenv_in_working_directory_cannot_set_database_url(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(f"DATABASE_URL={DECOY}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert Settings().database_url != DECOY


def test_dotenv_in_parent_directory_cannot_set_database_url(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(f"DATABASE_URL={DECOY}\n", encoding="utf-8")
    child = tmp_path / "repo"
    child.mkdir()
    monkeypatch.chdir(child)

    assert Settings().database_url != DECOY


def test_singleton_does_not_hold_a_dotenv_database_url():
    assert settings.database_url == os.environ["DATABASE_URL"]
