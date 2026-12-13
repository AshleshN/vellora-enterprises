"""Add delivery details and selected payment method to orders.

Revision ID: 0003_order_delivery
Revises: 0002_hybrid_catalog
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0003_order_delivery"
down_revision = "0002_hybrid_catalog"
branch_labels = None
depends_on = None


def upgrade():
    inspector = inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("order")}
    additions = [
        ("buyer_name", sa.Column("buyer_name", sa.String(length=120), nullable=False, server_default="")),
        ("phone", sa.Column("phone", sa.String(length=25), nullable=False, server_default="")),
        ("address_line1", sa.Column("address_line1", sa.String(length=200), nullable=False, server_default="")),
        ("address_line2", sa.Column("address_line2", sa.String(length=200), nullable=True)),
        ("city", sa.Column("city", sa.String(length=100), nullable=False, server_default="")),
        ("state", sa.Column("state", sa.String(length=100), nullable=False, server_default="")),
        ("postal_code", sa.Column("postal_code", sa.String(length=20), nullable=False, server_default="")),
        ("country", sa.Column("country", sa.String(length=2), nullable=False, server_default="IN")),
        ("payment_method", sa.Column("payment_method", sa.String(length=20), nullable=False, server_default="card")),
    ]
    for name, column in additions:
        if name not in columns:
            op.add_column("order", column)


def downgrade():
    pass
