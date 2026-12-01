"""add note author

Revision ID: 6864b8313272
Revises: fd00c6ff2108
Create Date: 2026-12-01 11:47:00.123871

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "6864b8313272"
down_revision: str | Sequence[str] | None = "fd00c6ff2108"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("notes", sa.Column("author", sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("notes", "author")
