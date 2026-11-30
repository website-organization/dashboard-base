import sqlalchemy as sa
from alembic import op

revision = "runtime_sessions_53"
down_revision = "report_deletion_52"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "runtime_sessions",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("stopped_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_runtime_sessions_started_at", "runtime_sessions", ["started_at"])


def downgrade():
    op.drop_table("runtime_sessions")
