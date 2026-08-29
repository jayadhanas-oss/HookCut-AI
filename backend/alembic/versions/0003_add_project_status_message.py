"""add project status_message

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-29

"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("status_message", sa.String(200), nullable=True))


def downgrade() -> None:
    op.drop_column("projects", "status_message")
