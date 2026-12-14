"""Create the Vellora support inbox.

Revision ID: 0006_contact_messages
Revises: 0005_checkout_idempotency
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0006_contact_messages"
down_revision = "0005_checkout_idempotency"
branch_labels = None
depends_on = None


def upgrade():
    if "contact_message" in inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "contact_message",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=120), nullable=False),
        sa.Column("subject", sa.String(length=160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_resolved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade():
    if "contact_message" in inspect(op.get_bind()).get_table_names():
        op.drop_table("contact_message")
