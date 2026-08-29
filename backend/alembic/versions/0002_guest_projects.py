"""anonymous guest projects: unguessable public_id, optional user_id

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-29

"""
import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.sql import column, table

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("projects", "user_id", existing_type=sa.Integer(), nullable=True)

    op.add_column("projects", sa.Column("public_id", sa.String(36), nullable=True))
    op.add_column("clips", sa.Column("public_id", sa.String(36), nullable=True))

    bind = op.get_bind()

    projects_table = table("projects", column("id", sa.Integer), column("public_id", sa.String))
    for (row_id,) in bind.execute(sa.select(projects_table.c.id)).fetchall():
        bind.execute(
            projects_table.update()
            .where(projects_table.c.id == row_id)
            .values(public_id=str(uuid.uuid4()))
        )

    clips_table = table("clips", column("id", sa.Integer), column("public_id", sa.String))
    for (row_id,) in bind.execute(sa.select(clips_table.c.id)).fetchall():
        bind.execute(
            clips_table.update()
            .where(clips_table.c.id == row_id)
            .values(public_id=str(uuid.uuid4()))
        )

    op.alter_column("projects", "public_id", existing_type=sa.String(36), nullable=False)
    op.alter_column("clips", "public_id", existing_type=sa.String(36), nullable=False)

    op.create_unique_constraint("uq_projects_public_id", "projects", ["public_id"])
    op.create_unique_constraint("uq_clips_public_id", "clips", ["public_id"])
    op.create_index("ix_projects_public_id", "projects", ["public_id"])
    op.create_index("ix_clips_public_id", "clips", ["public_id"])


def downgrade() -> None:
    op.drop_index("ix_clips_public_id", table_name="clips")
    op.drop_index("ix_projects_public_id", table_name="projects")
    op.drop_constraint("uq_clips_public_id", "clips", type_="unique")
    op.drop_constraint("uq_projects_public_id", "projects", type_="unique")
    op.drop_column("clips", "public_id")
    op.drop_column("projects", "public_id")
    op.alter_column("projects", "user_id", existing_type=sa.Integer(), nullable=False)
