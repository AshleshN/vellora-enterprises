"""Add idempotency token for checkout submissions.

Revision ID: 0005_checkout_idempotency
Revises: 0004_cod_fee
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0005_checkout_idempotency"
down_revision = "0004_cod_fee"
branch_labels = None
depends_on = None


def upgrade():
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("order")}
    if "checkout_token" not in columns:
        op.add_column("order", sa.Column("checkout_token", sa.String(length=64), nullable=True))
    indexes = {index["name"] for index in inspect(op.get_bind()).get_indexes("order")}
    if "ix_order_checkout_token" not in indexes:
        op.create_index("ix_order_checkout_token", "order", ["checkout_token"], unique=True)


def downgrade():
    op.drop_index("ix_order_checkout_token", table_name="order")
    op.drop_column("order", "checkout_token")
