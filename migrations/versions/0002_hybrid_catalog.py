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

    tables = set(inspect(bind).get_table_names())
    if "order" not in tables:
        op.create_table(
            "order",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("currency", sa.String(length=3), nullable=False),
            sa.Column("total_amount", sa.Float(), nullable=False),
            sa.Column("stripe_checkout_session_id", sa.String(length=255), nullable=True, unique=True),
            sa.Column("stripe_payment_intent_id", sa.String(length=255), nullable=True, unique=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_order_user_id", "order", ["user_id"])
        op.create_index("ix_order_status", "order", ["status"])
    if "order_item" not in set(inspect(bind).get_table_names()):
        op.create_table(
            "order_item",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("order.id", ondelete="CASCADE"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("product.id", ondelete="SET NULL"), nullable=True),
            sa.Column("product_name", sa.String(length=200), nullable=False),
            sa.Column("sku", sa.String(length=80), nullable=True),
            sa.Column("unit_price", sa.Float(), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.Column("currency", sa.String(length=3), nullable=False),
        )
        op.create_index("ix_order_item_order_id", "order_item", ["order_id"])
    if "payment_event" not in set(inspect(bind).get_table_names()):
        op.create_table(
            "payment_event",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("provider_event_id", sa.String(length=255), nullable=False, unique=True),
            sa.Column("event_type", sa.String(length=120), nullable=False),
            sa.Column("received_at", sa.DateTime(), nullable=False),
            sa.Column("processed_at", sa.DateTime(), nullable=True),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("order.id", ondelete="SET NULL"), nullable=True),
        )


def downgrade():
    # Preserve product and click data; rollback intentionally avoids destructive drops.
    pass
