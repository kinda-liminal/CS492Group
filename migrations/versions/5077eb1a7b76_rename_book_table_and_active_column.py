"""Rename book table and active column

Revision ID: 5077eb1a7b76
Revises: 87d25e6a031f
Create Date: 2026-11-29 17:00:19.974362

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5077eb1a7b76'
down_revision: Union[str, Sequence[str], None] = '87d25e6a031f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade the book table."""
    op.rename_table("book", "books")
    op.alter_column(
        "books",
        "active",
        new_column_name="is_active",
    )


def downgrade() -> None:
    """Reverse the book table changes."""
    op.alter_column(
        "books",
        "is_active",
        new_column_name="active",
    )
    op.rename_table("books", "book")
