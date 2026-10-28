import sqlalchemy as sa
from alembic import op

revision = "payments_17"
down_revision = "banking_16"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("invoices", sa.Column("received_amount", sa.Numeric(24, 2), server_default="0", nullable=False))
    op.add_column("invoices", sa.Column("payment_checked_at", sa.DateTime(timezone=True)))
    op.alter_column("payments", "amount", type_=sa.Numeric(18, 2), existing_nullable=False)
    op.add_column("payments", sa.Column("currency", sa.String(3), server_default="EUR", nullable=False))
    op.add_column("payments", sa.Column("assignment_source", sa.String(20), server_default="NONE", nullable=False))
    op.add_column("payments", sa.Column("review_reason", sa.String(80)))
    op.add_column("payments", sa.Column("version", sa.Integer(), server_default="1", nullable=False))
    op.add_column("payments", sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_foreign_key("fk_payments_bank_transaction_id", "payments", "bank_transactions", ["bank_transaction_id"], ["id"])
    op.create_table(
        "payment_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("payments.id"), nullable=False),
        sa.Column("previous_invoice_id", sa.Integer(), sa.ForeignKey("invoices.id")),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("invoices.id")),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("payment_id", "version"),
    )
    op.create_index("ix_payment_reviews_payment_id", "payment_reviews", ["payment_id"])
    op.execute(
        "INSERT INTO jobs (kind,deduplication_key,payload,status,attempts) "
        "SELECT 'PAYMENT_MATCH','payment-migration:17','{}'::jsonb,'PENDING',0 "
        "WHERE EXISTS (SELECT 1 FROM bank_transactions) ON CONFLICT (deduplication_key) DO NOTHING"
    )


def downgrade():
    op.drop_table("payment_reviews")
    op.drop_constraint("fk_payments_bank_transaction_id", "payments", type_="foreignkey")
    for name in ["created_at", "version", "review_reason", "assignment_source", "currency"]:
        op.drop_column("payments", name)
    op.alter_column("payments", "amount", type_=sa.Numeric(12, 2), existing_nullable=False)
    op.drop_column("invoices", "payment_checked_at")
    op.drop_column("invoices", "received_amount")
