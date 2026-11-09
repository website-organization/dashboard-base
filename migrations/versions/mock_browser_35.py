import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "mock_browser_35"
down_revision = "mock_runs_34"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mock_browser_tasks",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("case_id", sa.Integer(), sa.ForeignKey("mock_run_sites.id"), nullable=False),
        sa.Column("operation", sa.String(30), nullable=False),
        sa.Column("version", sa.String(100), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("proof", postgresql.JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("case_id", "operation", "version", name="mock_browser_tasks_step"),
    )
    op.create_index("ix_mock_browser_tasks_case_id", "mock_browser_tasks", ["case_id"])


def downgrade():
    op.drop_index("ix_mock_browser_tasks_case_id", "mock_browser_tasks")
    op.drop_table("mock_browser_tasks")
