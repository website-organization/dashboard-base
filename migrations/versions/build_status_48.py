import sqlalchemy as sa
from alembic import op

revision = "build_status_48"
down_revision = "presentation_views_47"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column("website_builds", "status", existing_type=sa.String(20), type_=sa.String(64), existing_nullable=False)


def downgrade():
    op.alter_column("website_builds", "status", existing_type=sa.String(64), type_=sa.String(20), existing_nullable=False)
