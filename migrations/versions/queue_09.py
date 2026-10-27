import sqlalchemy as sa
from alembic import op

revision = "queue_09"
down_revision = "initial_08"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("jobs", sa.Column("lease_token", sa.String(32), nullable=True))
    op.create_table(
        "job_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("jobs.id"), nullable=False),
        sa.Column("event", sa.String(80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_job_logs_job_id", "job_logs", ["job_id"])


def downgrade():
    op.drop_table("job_logs")
    op.drop_column("jobs", "lease_token")
