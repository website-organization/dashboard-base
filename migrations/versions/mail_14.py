import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "mail_14"
down_revision = "health_13"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mail_deliveries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_key", sa.String(160), nullable=False),
        sa.Column("customer_id", sa.String(8), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("template", sa.String(20), nullable=False),
        sa.Column("sender", sa.String(254), nullable=False),
        sa.Column("recipient", sa.String(254), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("message_id", sa.String(180), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("context", postgresql.JSONB(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("provider_draft_id", sa.String(160)),
        sa.Column("provider_message_id", sa.String(160)),
        sa.Column("attempted_at", sa.DateTime(timezone=True)),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(80)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("business_key"),
        sa.UniqueConstraint("message_id"),
    )
    op.create_index("ix_mail_deliveries_customer_id", "mail_deliveries", ["customer_id"])
    op.create_index("ix_mail_deliveries_status", "mail_deliveries", ["status"])


def downgrade():
    op.drop_table("mail_deliveries")
