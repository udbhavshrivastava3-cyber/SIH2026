"""raw materials, suppliers, location candidates + per-location prices

Revision ID: c9d0e1f2a3b4
Revises: b7c8d9e0f1a2
Create Date: 2026-09-18
"""
from alembic import op
import sqlalchemy as sa


revision = "c9d0e1f2a3b4"
down_revision = "b7c8d9e0f1a2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "raw_materials",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_id", sa.Integer(),
                  sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("unit", sa.String(length=30), nullable=False, server_default="kg"),
        sa.Column("monthly_quantity", sa.Float(), nullable=False, server_default="0"),
        sa.Column("supplier_name", sa.String(length=200), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_custom", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("current_price", sa.Float(), nullable=True),
        sa.Column("current_price_source", sa.String(length=30), nullable=True),
        sa.Column("current_price_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "raw_material_prices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("material_id", sa.Integer(),
                  sa.ForeignKey("raw_materials.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=30), nullable=True),
        sa.Column("source_type", sa.String(length=30), nullable=False, server_default="USER_ENTERED"),
        sa.Column("source_name", sa.String(length=200), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "suppliers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_id", sa.Integer(),
                  sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("materials_supplied", sa.String(length=500), nullable=True),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("location", sa.String(length=200), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "location_candidates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_id", sa.Integer(),
                  sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("label", sa.String(length=200), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("population", sa.Integer(), nullable=True),
        sa.Column("demand_note", sa.String(length=300), nullable=True),
        sa.Column("demand_level", sa.String(length=10), nullable=True),
        sa.Column("competition_count", sa.Integer(), nullable=True),
        sa.Column("rent", sa.Float(), nullable=True),
        sa.Column("transport_cost", sa.Float(), nullable=True),
        sa.Column("supplier_access", sa.String(length=10), nullable=True),
        sa.Column("accessibility", sa.String(length=10), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "location_material_prices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("location_id", sa.Integer(),
                  sa.ForeignKey("location_candidates.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("material_name", sa.String(length=200), nullable=False),
        sa.Column("unit", sa.String(length=30), nullable=False, server_default="kg"),
        sa.Column("price", sa.Float(), nullable=True),
        sa.Column("source_type", sa.String(length=30), nullable=False, server_default="USER_ENTERED"),
        sa.Column("source_name", sa.String(length=200), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("location_id", "material_name", name="uq_loc_material"),
    )
    op.create_table(
        "location_analyses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_id", sa.Integer(),
                  sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("location_id", sa.Integer(),
                  sa.ForeignKey("location_candidates.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("breakdown", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("location_analyses")
    op.drop_table("location_material_prices")
    op.drop_table("location_candidates")
    op.drop_table("suppliers")
    op.drop_table("raw_material_prices")
    op.drop_table("raw_materials")
