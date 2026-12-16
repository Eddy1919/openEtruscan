"""Pytest fixtures shared across the suite.

The default test backend used to be ``sqlite+aiosqlite:///:memory:``, which
silently bypassed every PostGIS, pgvector, and FTS feature the production code
depends on. Tests passed; prod surprises followed (see ROADMAP.md).

This module provides a real-Postgres fixture with three modes, in priority
order:

1. **CI / explicit DSN** — if ``DATABASE_URL`` is set to a Postgres URL we use
   it directly. This is the path GitHub Actions takes (the ``services:`` block
   in ``.github/workflows/ci.yml`` boots a Postgres + pgvector container).

2. **Local testcontainer** — if ``DATABASE_URL`` is unset, the
   ``testcontainers`` package is installed, *and the Docker daemon answers*,
   we spin a one-shot ``pgvector/pgvector:pg16`` container per test session
   and tear it down at the end. Engineers don't need to run ``docker run``
   themselves.

3. **SQLite fallback** — whenever (1) and (2) do not apply, fall back to
   SQLite. Tests that exercise PostGIS / pgvector / FTS are marked with
   ``pytest.mark.requires_postgres`` and are skipped here.

   "Do not apply" includes *Docker installed but not running*. That case used
   to raise out of the session fixture and ERROR every Postgres-backed test,
   which made ``pytest`` un-runnable for any contributor without a Docker
   daemon — while CONTRIBUTING.md promised no database was needed. Both the
   fixture and the collection hook now probe the daemon rather than trusting
   that an importable ``testcontainers`` means a reachable one.

A Postgres URL chosen by (1) or (2) is also exported for the session as
``DATABASE_URL`` and ``settings.database_url`` (psycopg2 form), so sync
``Corpus.load()`` callers hit the test database and never a developer's
``.env``. ``Base.metadata.create_all`` is run against it once per session. Per-test
isolation is delivered by truncating user tables in ``db_session``.
"""

from __future__ import annotations

import os

# Force test environment BEFORE any openetruscan import. settings() captures
# os.environ at first import, so anything set later (e.g. inside an individual
# test module) is too late and CORS / docs / debug toggles end up wrong.
os.environ.setdefault("ENVIRONMENT", "testing")
os.environ.setdefault("ENABLE_DOCS", "1")

# Never let a developer's .env choose the database. Settings loads `.env` and
# `../.env` from the working directory, so with DATABASE_URL unset, a dev
# DATABASE_URL pointing at a hosted database (Neon, prod) reached every sync
# `Corpus.load()` caller: TestFamilyGraph DELETEs and INSERTs inscriptions
# T1..T4 and runs `_ensure_db` DDL. An environment variable beats `.env`, so pin
# DATABASE_URL to the Settings default (the value a checkout with no .env gets)
# before openetruscan is imported. It is not a Postgres URL, so the fixture
# routing below (CI DSN / testcontainers / SQLite) is unchanged, and psycopg2
# rejects it as an invalid DSN without opening a connection. The `database_url`
# fixture repoints it at the session's own test database once one is chosen.
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "sqlite:///data/corpus.db"

import socket  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from collections.abc import AsyncGenerator, Generator  # noqa: E402
from contextlib import contextmanager, suppress  # noqa: E402
from functools import cache  # noqa: E402
from typing import Any  # noqa: E402

import pytest  # noqa: E402
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

_USER_TABLES = (
    # Order matters for FK cascade — children first.
    "inscription_aliases",
    "inscription_edition",
    "inscription_readings",
    "inscription_images",
    "indexed_documents",
    "lexicon_glosses",
    "relationships",
    "entities",
    "clans",
    "genetic_samples",
    "inscriptions",
    "data_sources",
    "provenance_audits",
    "language_word_embeddings",
    "proposed_anchors",
)


def _is_postgres_url(url: str | None) -> bool:
    return bool(url) and url.startswith(("postgres://", "postgresql://", "postgresql+asyncpg://"))


def _to_async_url(url: str) -> str:
    """Normalise a sync DSN to the asyncpg driver."""
    if url.startswith("postgresql+asyncpg://"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    return url


SQLITE_FALLBACK_URL = "sqlite+aiosqlite:///:memory:"


@contextmanager
def _pin_test_database_url(url: str) -> Generator[None, None, None]:
    """Point DATABASE_URL and ``settings.database_url`` at the test database.

    Sync ``Corpus.load()`` reads ``settings.database_url``, which otherwise
    holds the import-time guard value above. psycopg2 cannot parse the
    ``+asyncpg`` driver tag, so export the plain ``postgresql://`` form.
    """
    from openetruscan.core.config import settings

    sync_url = url.replace("postgresql+asyncpg://", "postgresql://", 1)
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATABASE_URL", sync_url)
        mp.setattr(settings, "database_url", sync_url)
        yield


def _wait_for_port(host: str, port: int, timeout_s: float = 30.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        with suppress(OSError), socket.create_connection((host, port), timeout=1.0):
            return
        time.sleep(0.5)
    raise TimeoutError(f"Postgres at {host}:{port} did not accept connections within {timeout_s}s")


@pytest.fixture(scope="session")
def database_url() -> Generator[str, None, None]:
    """Resolve the DSN for the test session, booting a testcontainer if needed."""

    explicit = os.environ.get("DATABASE_URL")
    if _is_postgres_url(explicit):
        # CI path: Postgres container already up via `services:`.
        url = _to_async_url(explicit)
        with _pin_test_database_url(url):
            yield url
        return

    # Local path: testcontainers, but only if it can actually deliver. The
    # probe covers both "package missing" and "Docker daemon unreachable";
    # `pip install -e ".[dev]"` always installs the package, so the second is
    # by far the common case and it used to raise straight out of this fixture
    # and ERROR every Postgres-backed test. It must reach the same SQLite
    # fallback as a missing package, or CONTRIBUTING's "you do not need a
    # database" is false for anyone without a running daemon.
    #
    # CI never reaches here — it sets DATABASE_URL and returned above — so this
    # fallback cannot mask a broken CI service container.
    if not _testcontainers_available():
        yield SQLITE_FALLBACK_URL
        return

    from testcontainers.postgres import PostgresContainer

    # `pgvector/pgvector:pg16` ships pgvector. PostGIS is NOT in this image,
    # so tests that need PostGIS still need a manual setup or a dedicated
    # image — see `requires_postgis` marker.
    #
    # Construction talks to the daemon (it builds a DockerClient), so it is
    # inside the guarded block along with start() — a daemon that dies between
    # the probe and here still degrades to SQLite rather than erroring.
    try:
        container = PostgresContainer("pgvector/pgvector:pg16")
        container.start()
    except Exception as exc:  # noqa: BLE001 -- any Docker failure means no container
        warnings.warn(
            f"testcontainers could not start Postgres ({type(exc).__name__}: {exc}) — "
            f"falling back to SQLite. Postgres-backed tests will SKIP, not run. "
            f"Start Docker, or set DATABASE_URL, to exercise them locally.",
            stacklevel=1,
        )
        yield SQLITE_FALLBACK_URL
        return

    try:
        host = container.get_container_host_ip()
        port = int(container.get_exposed_port(5432))
        _wait_for_port(host, port)
        url = (
            f"postgresql+asyncpg://{container.username}:{container.password}"
            f"@{host}:{port}/{container.dbname}"
        )
        with _pin_test_database_url(url):
            yield url
    finally:
        container.stop()


@pytest.fixture(scope="session")
def has_pgvector(database_url: str) -> bool:
    """True when the test backend supports pgvector."""
    # SQLite fallback obviously does not.
    if database_url.startswith("sqlite"):
        return False
    return True


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def engine(database_url: str) -> AsyncGenerator[Any, None]:
    """One async engine per test session."""

    eng = create_async_engine(database_url, future=True)

    if not database_url.startswith("sqlite"):
        # Extension setup. Each CREATE EXTENSION runs on its own connection so
        # one failure does not poison the other — but a failure is NEVER
        # silent: a missing extension downgrades a whole family of tests to
        # skips, and a green-but-hollow CI run is exactly how the pgvector
        # search path went untested for months. CI uses pgvector/pgvector
        # (which lacks postgis), local testcontainers likewise; postgis-only
        # tests carry their own skip markers.
        for ext in ("vector", "postgis"):
            try:
                async with eng.begin() as conn:
                    await conn.execute(text(f"CREATE EXTENSION IF NOT EXISTS {ext}"))
            except Exception as exc:  # noqa: BLE001 -- extension may not be available
                warnings.warn(
                    f"extension {ext!r} unavailable on {database_url.split('@')[-1]}: "
                    f"{exc} — dependent tests will SKIP, not fail. If this is CI, "
                    f"the service image is wrong.",
                    stacklevel=1,
                )

    # Build the schema. We use ORM metadata.create_all (rather than alembic)
    # because the test container starts empty and we want a single, fast
    # bootstrap. The Alembic chain itself is exercised by tests/test_migrations.py.
    from openetruscan.db.models import Base

    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # The multilingual `language_word_embeddings` table uses pgvector
    # (vector(768) — XLM-R-base hidden dim), which has no SQLAlchemy
    # ORM type without an extra dep. Create it manually here so
    # multilingual-using tests have somewhere to write.
    if not database_url.startswith("sqlite"):
        try:
            async with eng.begin() as conn:
                await conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS language_word_embeddings (
                            language          TEXT       NOT NULL,
                            word              TEXT       NOT NULL,
                            vector            vector(768) NOT NULL,
                            frequency         INTEGER,
                            source            TEXT,
                            embedder          TEXT       NOT NULL DEFAULT 'mock',
                            embedder_revision TEXT       NOT NULL DEFAULT 'test',
                            created_at        TIMESTAMPTZ DEFAULT now(),
                            -- Post-T2.3: PK includes (embedder, embedder_revision) so
                            -- two partitions can coexist for the same (language, word).
                            -- The NOT NULL DEFAULT on embedder_revision lets older
                            -- tests that didn't specify it keep passing — they all
                            -- land in the implicit 'mock'/'test' partition.
                            PRIMARY KEY (language, word, embedder, embedder_revision)
                        )
                        """
                    )
                )
        except Exception as exc:  # noqa: BLE001 -- pgvector may not be available
            warnings.warn(
                f"language_word_embeddings table not created ({exc}) — "
                f"multilingual/embedding tests will SKIP.",
                stacklevel=1,
            )

    try:
        yield eng
    finally:
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await eng.dispose()


@pytest_asyncio.fixture(loop_scope="session")
async def db_session(engine) -> AsyncGenerator[AsyncSession, None]:
    """A clean AsyncSession per test, truncating user tables on entry.

    The truncation runs through a *separate* short-lived session and is
    committed up-front. Mixing it into the test's session ran into asyncpg's
    "another operation is in progress" error when the test code expected a
    fresh transaction state.

    ``loop_scope="session"`` is required because the ``engine`` fixture is
    session-scoped and its asyncpg connection pool is bound to the session
    event loop. Without this, pytest-asyncio gives this fixture a
    function-scoped loop and the pooled connections cross loops, which
    asyncpg refuses with "another operation is in progress".
    """
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    # Pre-test cleanup in its own session so the test's session starts clean.
    async with sessionmaker() as cleanup:
        # Commit per table: a rollback after a missing table (SQLite has no
        # language_word_embeddings) would otherwise undo every DELETE before it.
        for tbl in _USER_TABLES:
            try:
                await cleanup.execute(text(f"DELETE FROM {tbl}"))
                await cleanup.commit()
            except Exception:  # noqa: BLE001 -- table may not exist on this backend
                await cleanup.rollback()

    async with sessionmaker() as session:
        yield session


# ---------------------------------------------------------------------------
# Shared API-test fixtures
# ---------------------------------------------------------------------------
#
# `client` and `sample_data` were originally defined inside test_server.py.
# Promoted to conftest.py so other test modules (test_multilingual.py,
# anything new) can mount the FastAPI app + a Postgres-backed repository
# without duplicating fixture wiring. Per-test turnaround is unchanged.


@pytest_asyncio.fixture(loop_scope="session")
async def client(db_session):
    """Mounted FastAPI ASGI client backed by the per-test session."""
    from httpx import ASGITransport, AsyncClient

    from openetruscan.api.server import app
    from openetruscan.db.session import get_session

    def override_get_session():
        yield db_session

    app.dependency_overrides[get_session] = override_get_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(loop_scope="session")
async def sample_data(db_session):
    """Three canonical inscriptions used across multiple test modules."""
    from openetruscan.db.repository import InscriptionData, InscriptionRepository

    repo = InscriptionRepository(db_session)
    test_data = [
        InscriptionData(
            id="ETR_001",
            raw_text="LARTHAL",
            canonical="larθal",
            findspot="Cerveteri",
            findspot_lat=42.0,
            findspot_lon=12.0,
            language="etruscan",
            classification="funerary",
        ),
        InscriptionData(
            id="ETR_002",
            raw_text="ARNTH",
            canonical="arnθ",
            findspot="Tarquinia",
            findspot_lat=42.5,
            findspot_lon=11.5,
            language="etruscan",
            classification="funerary",
            # ETR_002 carries a date and TM id so the structured-query
            # tests can exercise chronology + cross-corpus paths against
            # the same fixture.
            date_approx=-600,
            trismegistos_id="TM_12345",
        ),
        InscriptionData(
            id="ETR_003",
            raw_text="TEST",
            canonical="test",
            findspot="Rome",
            findspot_lat=41.9,
            findspot_lon=12.5,
            language="latin",
            classification="legal",
        ),
    ]
    for item in test_data:
        await repo.add(item)
    await db_session.commit()
    return test_data


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "requires_postgres: skip if the test backend is SQLite",
    )
    config.addinivalue_line(
        "markers",
        "requires_postgis: skip if the PostGIS extension is unavailable",
    )
    config.addinivalue_line(
        "markers",
        "requires_pgvector: skip if the pgvector extension is unavailable",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip postgres-only tests when running on SQLite."""
    explicit = os.environ.get("DATABASE_URL", "")
    on_postgres = _is_postgres_url(explicit) or _testcontainers_available()
    if on_postgres:
        return
    skip_pg = pytest.mark.skip(
        reason="requires Postgres backend (set DATABASE_URL, or install testcontainers "
        "and start Docker)"
    )
    for item in items:
        if any(
            m.name in {"requires_postgres", "requires_postgis", "requires_pgvector"}
            for m in item.iter_markers()
        ):
            item.add_marker(skip_pg)


@cache
def _testcontainers_available() -> bool:
    """True only if testcontainers can *actually* give us Postgres.

    An importable package is not enough. ``pip install -e ".[dev]"`` always
    installs testcontainers, so the import check alone reported "Postgres
    available" on every dev machine — including those with Docker stopped,
    where the container then failed to start and Postgres-backed tests errored
    instead of skipping. Probe the daemon.

    Cached: the collection hook and the session fixture both ask, and a daemon
    that appears mid-session would desync the skip decisions from the backend
    the fixture already chose.
    """
    try:
        from testcontainers.core.docker_client import DockerClient
    except ImportError:
        return False
    try:
        DockerClient().client.ping()
    except Exception:  # noqa: BLE001 -- daemon down, socket denied, no network
        return False
    return True
