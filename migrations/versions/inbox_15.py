import sqlalchemy as sa
from alembic import op

revision = "inbox_15"
down_revision = "mail_14"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mailboxes",
        sa.Column("account", sa.String(254), primary_key=True),
        sa.Column("history_id", sa.String(32), nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("page_token", sa.Text()),
        sa.Column("full_sync_history", sa.String(32)),
        sa.Column("last_synced_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(80)),
    )
    op.create_table(
        "mail_receipts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account", sa.String(254), sa.ForeignKey("mailboxes.account"), nullable=False),
        sa.Column("provider_id", sa.String(160), nullable=False),
        sa.Column("customer_id", sa.String(8), sa.ForeignKey("customers.id")),
        sa.Column("update_request_id", sa.Integer(), sa.ForeignKey("update_requests.id"), unique=True),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("reason", sa.String(80)),
        sa.Column("sender", sa.String(254)),
        sa.Column("received_at", sa.DateTime(timezone=True)),
        sa.Column("content_sha256", sa.String(64)),
        sa.Column("content", sa.LargeBinary()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("account", "provider_id"),
    )
    op.create_index("ix_mail_receipts_status", "mail_receipts", ["status"])


def downgrade():
    op.drop_table("mail_receipts")
    op.drop_table("mailboxes")
