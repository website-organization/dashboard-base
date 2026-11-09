import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "mock_runs_34"
down_revision = "mock_sites_33"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mock_runs",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("requested_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("request_key", sa.String(32), nullable=False, unique=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("active_slot", sa.Integer(), unique=True),
        sa.Column("stage", sa.String(40), nullable=False),
        sa.Column("report", postgresql.JSONB(), nullable=False),
        sa.Column("error", sa.String(160)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "(status IN ('QUEUED', 'RUNNING', 'RESETTING') AND active_slot IS NOT NULL AND active_slot = 1) "
            "OR (status IN ('PASSED', 'FAILED') AND active_slot IS NULL)",
            name="mock_runs_active_status",
        ),
    )
    op.create_table(
        "mock_run_sites",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.String(32), sa.ForeignKey("mock_runs.id"), nullable=False),
        sa.Column("slug", sa.String(63), sa.ForeignKey("mock_sites.slug"), nullable=False),
        sa.Column("customer_id", sa.String(8), sa.ForeignKey("customers.id"), unique=True),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("invoices.id"), unique=True),
        sa.Column("transaction_id", sa.String(64), sa.ForeignKey("bank_transactions.id"), unique=True),
        sa.Column("invoice_message", sa.LargeBinary()),
        sa.Column("invoice_message_sha256", sa.String(64)),
        sa.Column("stage", sa.String(40), nullable=False),
        sa.Column("report", postgresql.JSONB(), nullable=False),
        sa.UniqueConstraint("run_id", "slug", name="mock_run_sites_owned_slug"),
    )
    op.create_index("ix_mock_run_sites_run_id", "mock_run_sites", ["run_id"])


def downgrade():
    op.drop_index("ix_mock_run_sites_run_id", "mock_run_sites")
    op.drop_table("mock_run_sites")
    op.drop_table("mock_runs")
