import sqlalchemy as sa
from alembic import op

revision = "report_deletion_52"
down_revision = "job_reports_51"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("jobs", sa.Column("report_deleted_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.drop_column("jobs", "report_deleted_at")
