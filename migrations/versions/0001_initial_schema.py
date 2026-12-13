"""Create missing Vellora tables without replacing existing data.

Revision ID: 0001_initial_schema
Revises:
"""
from alembic import op
from flask import current_app

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # create_all is additive: existing tables and user records are not dropped.
    db = current_app.extensions["sqlalchemy"]
    db.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade():
    # Deliberately non-destructive. Production data must never be dropped by
    # rolling back this baseline migration.
    pass
