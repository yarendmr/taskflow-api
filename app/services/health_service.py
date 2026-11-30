
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session


def is_database_ready(db: Session) -> bool:
    """Check whether the database can execute a simple query."""

    try:
        result = db.execute(text("SELECT 1")).scalar_one()
        return result == 1

    except SQLAlchemyError:
        return False
