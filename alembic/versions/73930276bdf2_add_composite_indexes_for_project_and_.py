"""add composite indexes for project and task listings

Revision ID: 73930276bdf2
Revises: 94f69fd864b7
Create Date: 2026-12-01 10:14:07.597122

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '73930276bdf2'
down_revision: Union[str, Sequence[str], None] = '94f69fd864b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    """Add composite indexes for project and task listings."""
    op.create_index(
        "ix_projects_owner_id_id",
        "projects",
        ["owner_id", "id"],
        unique=False,
    )

    op.create_index(
        "ix_tasks_project_id_id",
        "tasks",
        ["project_id", "id"],
        unique=False,
    )


def downgrade() -> None:
    """Remove the composite indexes."""
    op.drop_index(
        "ix_tasks_project_id_id",
        table_name="tasks",
    )

    op.drop_index(
        "ix_projects_owner_id_id",
        table_name="projects",
    )
