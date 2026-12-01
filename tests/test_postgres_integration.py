import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_POSTGRES_TESTS") != "1",
    reason="PostgreSQL integration tests are opt-in.",
)


@pytest.fixture(scope="module")
def postgres_engine():
    """Connect only to the isolated local PostgreSQL test database."""

    url = URL.create(
        drivername="postgresql+psycopg",
        username="taskflow_test",
        password="local_test_only_password",
        host="127.0.0.1",
        port=55432,
        database="taskflow_test",
    )

    assert url.host == "127.0.0.1"
    assert url.port == 55432
    assert url.database == "taskflow_test"
    assert url.username == "taskflow_test"

    engine = create_engine(url, pool_pre_ping=True)

    try:
        with engine.connect() as connection:
            database, role = connection.execute(
                text("SELECT current_database(), current_user")
            ).one()

            assert database == "taskflow_test"
            assert role == "taskflow_test"

        yield engine
    finally:
        engine.dispose()


def test_postgresql_connection(postgres_engine):
    """Verify the PostgreSQL test database connection."""

    with postgres_engine.connect() as connection:
        database = connection.scalar(
            text("SELECT current_database()")
        )

        assert database == "taskflow_test"


def test_postgresql_transaction_rollback(postgres_engine):
    """Verify that PostgreSQL rolls back uncommitted changes."""

    with postgres_engine.connect() as connection:
        connection.execute(text("""
            CREATE TEMP TABLE pg_transaction_test (
                id INTEGER PRIMARY KEY
            ) ON COMMIT PRESERVE ROWS
        """))
        connection.commit()

        connection.execute(
            text("INSERT INTO pg_transaction_test (id) VALUES (1)")
        )

        count_before = connection.scalar(
            text("SELECT COUNT(*) FROM pg_transaction_test")
        )
        assert count_before == 1

        connection.rollback()

        count_after = connection.scalar(
            text("SELECT COUNT(*) FROM pg_transaction_test")
        )
        assert count_after == 0


@pytest.fixture
def postgres_schema_engine(postgres_engine):
    """Create real application tables in an isolated PostgreSQL schema."""
    from uuid import uuid4

    from app.db.base import Base

    schema_name = f"it_{uuid4().hex}"

    with postgres_engine.begin() as connection:
        connection.execute(
            text(f'CREATE SCHEMA "{schema_name}"')
        )

    isolated_engine = postgres_engine.execution_options(
        schema_translate_map={None: schema_name}
    )

    try:
        Base.metadata.create_all(bind=isolated_engine)
        yield isolated_engine
    finally:
        with postgres_engine.begin() as connection:
            connection.execute(
                text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE')
            )


def test_postgresql_rejects_project_without_owner(
    postgres_schema_engine,
):
    """A project cannot reference a nonexistent user."""
    from sqlalchemy import insert
    from sqlalchemy.exc import IntegrityError

    from app.models.project import Project

    with (
        pytest.raises(IntegrityError),
        postgres_schema_engine.begin() as connection,
    ):
        connection.execute(
                insert(Project).values(
                name="Invalid Owner Project",
                owner_id=999999,
            )
        )


def test_postgresql_rejects_task_without_project(
    postgres_schema_engine,
):
    """A task cannot reference a nonexistent project."""
    from sqlalchemy import insert
    from sqlalchemy.exc import IntegrityError

    from app.models.task import Task

    with (
        pytest.raises(IntegrityError),
        postgres_schema_engine.begin() as connection,
    ):
        connection.execute(
            insert(Task).values(
            title="Invalid Project Task",
            project_id=999999,
        )
        )


def test_postgresql_project_delete_cascades_to_tasks(
    postgres_schema_engine,
):
    """Deleting a project also deletes its tasks."""
    from sqlalchemy import delete, func, insert, select

    from app.models.project import Project
    from app.models.task import Task
    from app.models.user import User

    with postgres_schema_engine.begin() as connection:
        owner_id = connection.execute(
        insert(User)
        .values(
            email="cascade-owner@example.test",
            hashed_password="unused-test-hash",
        )
        .returning(User.id)
        ).scalar_one()

        project_id = connection.execute(
            insert(Project)
            .values(
                name="Cascade Test Project",
                owner_id=owner_id,
            )
            .returning(Project.id)
        ).scalar_one()

        connection.execute(
            insert(Task).values(
                title="Task To Be Deleted",
                project_id=project_id,
            )
        )

        task_count_before = connection.scalar(
            select(func.count())
            .select_from(Task)
            .where(Task.project_id == project_id)
        )

        assert task_count_before == 1

        connection.execute(
            delete(Project).where(Project.id == project_id)
        )

        task_count_after = connection.scalar(
            select(func.count())
            .select_from(Task)
            .where(Task.project_id == project_id)
        )

        assert task_count_after == 0
