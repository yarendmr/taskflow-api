"""Production startup: apply Alembic migrations, then start FastAPI."""

import os
import sys

from alembic.config import Config

from alembic import command


def main() -> None:
    """Run schema migrations before accepting HTTP traffic."""
    command.upgrade(Config("alembic.ini"), "head")

    os.execvp(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            os.environ.get("PORT", "8000"),
            "--no-access-log",
        ],
    )


if __name__ == "__main__":
    main()
