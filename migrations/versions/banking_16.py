import sqlalchemy as sa
from alembic import op

revision = "banking_16"
down_revision = "inbox_15"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "bank_accounts",
        sa.Column("iban", sa.String(34), primary_key=True),
        sa.Column("first_date", sa.Date(), nullable=False),
        sa.Column("checked_through", sa.Date()),
        sa.Column("last_synced_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(80)),
    )
    op.create_table(
        "bank_transactions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("account", sa.String(34), sa.ForeignKey("bank_accounts.iban"), nullable=False),
        sa.Column("signature", sa.String(64), nullable=False),
        sa.Column("occurrence", sa.Integer(), nullable=False),
        sa.Column("booking_date", sa.Date(), nullable=False),
        sa.Column("value_date", sa.Date()),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("reference", sa.Text(), nullable=False),
        sa.Column("details", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("account", "signature", "occurrence"),
    )
    op.create_index("ix_bank_transactions_account", "bank_transactions", ["account"])
    op.create_index("ix_bank_transactions_booking_date", "bank_transactions", ["booking_date"])


def downgrade():
    op.drop_table("bank_transactions")
    op.drop_table("bank_accounts")
