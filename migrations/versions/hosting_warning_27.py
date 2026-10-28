import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "hosting_warning_27"
down_revision = "hosting_capacity_26"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("hosting_reservations", sa.Column("authorized_generation", sa.Integer()))
    op.create_table(
        "hosting_alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("episode", sa.Integer(), nullable=False),
        sa.CheckConstraint("id = 1 AND episode >= 0", name="hosting_alert_singleton"),
    )
    op.create_table(
        "system_mails",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_key", sa.String(160), nullable=False, unique=True),
        sa.Column("alert_id", sa.Integer(), sa.ForeignKey("hosting_alerts.id"), nullable=False),
        sa.Column("episode", sa.Integer(), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("recipient", sa.String(254), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("sender", sa.String(254)),
        sa.Column("message_id", sa.String(180), unique=True),
        sa.Column("content", sa.LargeBinary()),
        sa.Column("content_sha256", sa.String(64)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("provider_draft_id", sa.String(160)),
        sa.Column("provider_message_id", sa.String(160)),
        sa.Column("attempted_at", sa.DateTime(timezone=True)),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(80)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_system_mails_status", "system_mails", ["status"])


def downgrade():
    op.drop_table("system_mails")
    op.drop_table("hosting_alerts")
    op.drop_column("hosting_reservations", "authorized_generation")
