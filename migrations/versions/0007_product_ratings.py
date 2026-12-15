"""Add optional verified product ratings.

Revision ID: 0007_product_ratings
Revises: 0006_contact_messages
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0007_product_ratings"
down_revision = "0006_contact_messages"
branch_labels = None
depends_on = None


def upgrade():
    inspector = inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("product")}
    if "rating" not in columns:
        op.add_column("product", sa.Column("rating", sa.Float(), nullable=True))
    if "rating_count" not in columns:
        op.add_column("product", sa.Column("rating_count", sa.Integer(), nullable=True))


def downgrade():
    # Preserve catalogue data during rollback.
    pass
