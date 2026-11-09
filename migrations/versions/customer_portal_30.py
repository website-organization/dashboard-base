import sqlalchemy as sa
from alembic import op

revision = "customer_portal_30"
down_revision = "lead_overview_29"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "portal_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.String(8), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("update_request_id", sa.Integer(), sa.ForeignKey("update_requests.id"), nullable=False, unique=True),
        sa.Column("request_key", sa.String(64), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("question", sa.String(600)),
        sa.Column("reply_to_id", sa.Integer(), sa.ForeignKey("portal_requests.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("customer_id", "request_key"),
    )
    op.create_index("ix_portal_requests_customer_id", "portal_requests", ["customer_id"])
    op.create_table(
        "portal_uploads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_id", sa.Integer(), sa.ForeignKey("portal_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("filename", sa.String(150), nullable=False),
        sa.Column("content_type", sa.String(80), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("extracted_text", sa.Text()),
    )
    op.create_index("ix_portal_uploads_request_id", "portal_uploads", ["request_id"])
    op.create_table(
        "customer_subscriptions",
        sa.Column("customer_id", sa.String(8), sa.ForeignKey("customers.id"), primary_key=True),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("invoices.id"), nullable=False, unique=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("paid_until", sa.DateTime(timezone=True), nullable=False),
    )
    op.execute(
        "INSERT INTO customer_subscriptions(customer_id,invoice_id,started_at,paid_until) "
        "SELECT customer_id,id,payment_checked_at,payment_checked_at + INTERVAL '1 year' FROM invoices "
        "WHERE status='PAID' AND payment_checked_at IS NOT NULL AND received_amount>=amount"
    )
    op.create_table(
        "portal_login_limits",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
    )


def downgrade():
    op.drop_table("portal_login_limits")
    op.drop_table("customer_subscriptions")
    op.drop_index("ix_portal_uploads_request_id", "portal_uploads")
    op.drop_table("portal_uploads")
    op.drop_index("ix_portal_requests_customer_id", "portal_requests")
    op.drop_table("portal_requests")
