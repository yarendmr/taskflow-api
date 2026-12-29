"""Tests for the production startup entrypoint."""

import runpy
from unittest.mock import Mock, call

import pytest

from app import deploy


@pytest.mark.parametrize(
    ("port", "expected_port"),
    [(None, "8000"), ("10000", "10000")],
)
def test_production_entrypoint_migrates_before_starting_uvicorn(
    monkeypatch,
    port,
    expected_port,
):
    """Run migrations and then replace the process using the configured port."""
    if port is None:
        monkeypatch.delenv("PORT", raising=False)
    else:
        monkeypatch.setenv("PORT", port)

    operations = Mock()
    config = Mock()
    monkeypatch.setattr(deploy.command, "upgrade", operations.upgrade)
    monkeypatch.setattr(deploy.os, "execvp", operations.execvp)
    monkeypatch.setattr("alembic.config.Config", operations.config)
    operations.config.return_value = config

    # Exercise the same __main__ guard as python -m app.deploy, without
    # contacting a real database or replacing the test runner process.
    runpy.run_path(deploy.__file__, run_name="__main__")

    assert operations.mock_calls == [
        call.config("alembic.ini"),
        call.upgrade(config, "head"),
        call.execvp(
            deploy.sys.executable,
            [
                deploy.sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "0.0.0.0",
                "--port",
                expected_port,
                "--no-access-log",
            ],
        ),
    ]


def test_production_entrypoint_does_not_start_if_migration_fails(monkeypatch):
    """A migration failure must prevent the HTTP server from starting."""
    upgrade = Mock(side_effect=RuntimeError("Migration failed"))
    execvp = Mock()
    monkeypatch.setattr(deploy, "Config", Mock())
    monkeypatch.setattr(deploy.command, "upgrade", upgrade)
    monkeypatch.setattr(deploy.os, "execvp", execvp)

    with pytest.raises(RuntimeError, match="Migration failed"):
        deploy.main()

    upgrade.assert_called_once()
    execvp.assert_not_called()
