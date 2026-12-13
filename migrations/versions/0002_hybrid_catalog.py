"""Add hybrid commerce fields and affiliate click tracking.

Revision ID: 0002_hybrid_catalog
Revises: 0001_initial_schema
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0002_hybrid_catalog"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("product")}
    additions = [
        ("sale_type", sa.Column("sale_type", sa.String(length=20), nullable=False, server_default="direct")),
        ("currency", sa.Column("currency", sa.String(length=3), nullable=False, server_default="USD")),
        ("sku", sa.Column("sku", sa.String(length=80), nullable=True)),
        ("category", sa.Column("category", sa.String(length=80), nullable=False, server_default="general")),
        ("merchant_name", sa.Column("merchant_name", sa.String(length=120), nullable=True)),
        ("is_active", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true())),
        ("stock_quantity", sa.Column("stock_quantity", sa.Integer(), nullable=True)),
    ]
    for name, column in additions:
        if name not in columns:
            op.add_column("product", column)
    op.execute(sa.text("UPDATE product SET sale_type = 'affiliate' WHERE affiliate_link IS NOT NULL AND TRIM(affiliate_link) <> ''"))
    indexes = {index["name"] for index in inspect(bind).get_indexes("product")}
    if "ix_product_sku_unique" not in indexes:
        op.create_index("ix_product_sku_unique", "product", ["sku"], unique=True)
    if "cart_item" not in inspect(bind).get_table_names():
        op.create_table(
            "cart_item",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("product.id", ondelete="CASCADE"), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
            sa.UniqueConstraint("user_id", "product_id", name="uq_cart_user_product"),
        )
        op.create_index("ix_cart_item_user_id", "cart_item", ["user_id"])
    if "affiliate_click" not in inspect(bind).get_table_names():
        op.create_table(
            "affiliate_click",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("product.id", ondelete="SET NULL"), nullable=True),
            sa.Column("clicked_at", sa.DateTime(), nullable=False),
            sa.Column("referrer_user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="SET NULL"), nullable=True),
        )


def downgrade():
    # Preserve product and click data; rollback intentionally avoids destructive drops.
    pass
