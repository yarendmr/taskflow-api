"""Database connection and SQLAlchemy session management."""

from collections.abc import Generator

import certifi
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def make_database_url(environment: str) -> URL:
    """Verify the database server certificate in production."""
    connection_options: dict[str, str] = {}

    if environment == "production":
        connection_options = {
            "sslmode": "verify-full",
            "sslrootcert": certifi.where(),
        }

    return URL.create(
        drivername="postgresql+psycopg",
        username=settings.db_user,
        password=settings.db_password.get_secret_value(),
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
        query=connection_options,
    )


database_url = make_database_url(settings.app_env)

engine = create_engine(
    database_url,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
