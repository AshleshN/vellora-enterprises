"""Add Cash on Delivery fee to orders.

Revision ID: 0004_cod_fee
Revises: 0003_order_delivery
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0004_cod_fee"
down_revision = "0003_order_delivery"
branch_labels = None
depends_on = None


def upgrade():
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("order")}
    if "cod_fee" not in columns:
        op.add_column("order", sa.Column("cod_fee", sa.Float(), nullable=False, server_default="0"))


def downgrade():
    pass
