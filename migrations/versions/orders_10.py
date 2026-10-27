import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "orders_10"
down_revision = "queue_09"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "customer_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.String(8), sa.ForeignKey("customers.id"), nullable=False, unique=True),
        sa.Column("billing", postgresql.JSONB(), nullable=False),
        sa.Column("terms_version", sa.String(30), nullable=False),
        sa.Column("terms_text", sa.Text(), nullable=False),
        sa.Column("setup_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("annual_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("invoice_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade():
    op.drop_table("customer_orders")
