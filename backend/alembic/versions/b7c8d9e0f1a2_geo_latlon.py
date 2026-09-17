"""businesses/competitors lat+lon for the market map

Revision ID: b7c8d9e0f1a2
Revises: a1b2c3d4e5f6
Create Date: 2026-09-17
"""
from alembic import op
import sqlalchemy as sa

revision = "b7c8d9e0f1a2"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("businesses", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("businesses", sa.Column("longitude", sa.Float(), nullable=True))
    op.add_column("competitors", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("competitors", sa.Column("longitude", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("competitors", "longitude")
    op.drop_column("competitors", "latitude")
    op.drop_column("businesses", "longitude")
    op.drop_column("businesses", "latitude")
