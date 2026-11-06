"""Create the initial PostGIS schema.

Revision ID: 0001_initial_spatial_schema
Revises:
Create Date: 2026-11-06
"""

from alembic import op

from app.core.database import Base
from app.models import models  # noqa: F401

revision = "0001_initial_spatial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind(), checkfirst=True)
