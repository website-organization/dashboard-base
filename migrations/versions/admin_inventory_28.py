import sqlalchemy as sa
from alembic import op

revision = "admin_inventory_28"
down_revision = "hosting_warning_27"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("domains", sa.Column("live_published_at", sa.DateTime(timezone=True)))


def downgrade():
    op.drop_column("domains", "live_published_at")
