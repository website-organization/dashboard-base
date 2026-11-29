import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "job_reports_51"
down_revision = "job_controls_50"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "job_reports",
        sa.Column("build_id", sa.Integer(), sa.ForeignKey("website_builds.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("summary", JSONB(), nullable=False),
        sa.Column("report", JSONB(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table("job_reports")
