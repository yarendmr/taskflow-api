
from unittest.mock import Mock

from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.routers import system
from app.services.health_service import is_database_ready

# -----------------------------------------
# Database readiness service tests
# -----------------------------------------


def test_database_readiness_success():
    """A successful SELECT 1 should return True."""

    db = Mock()
    db.execute.return_value.scalar_one.return_value = 1

    result = is_database_ready(db)

    assert result is True
    db.execute.assert_called_once()

    query = db.execute.call_args.args[0]
    assert str(query) == "SELECT 1"


def test_database_readiness_unexpected_result():
    """An unexpected query result should return False."""

    db = Mock()
    db.execute.return_value.scalar_one.return_value = 0

    result = is_database_ready(db)

    assert result is False


def test_database_readiness_connection_error():
    """SQLAlchemy errors should return False."""

    db = Mock()
    db.execute.side_effect = SQLAlchemyError(
        "Simulated database connection failure"
    )

    result = is_database_ready(db)

    assert result is False


# -----------------------------------------
# Readiness API endpoint tests
# -----------------------------------------


def test_readiness_endpoint_success(client, monkeypatch):
    """Return HTTP 200 when the database is available."""

    monkeypatch.setattr(
        system,
        "is_database_ready",
        lambda db: True,
    )

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
    }


def test_readiness_endpoint_database_unavailable(
    client,
    monkeypatch,
):
    """Return HTTP 503 when the database is unavailable."""

    monkeypatch.setattr(
        system,
        "is_database_ready",
        lambda db: False,
    )

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Database is unavailable.",
    }
