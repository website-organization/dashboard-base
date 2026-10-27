import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "invoices_11"
down_revision = "orders_10"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("invoices", sa.Column("document", sa.LargeBinary(), nullable=True))
    op.add_column("invoices", sa.Column("document_sha256", sa.String(64), nullable=True))
    op.add_column("invoices", sa.Column("snapshot", postgresql.JSONB(), nullable=True))


def downgrade():
    op.drop_column("invoices", "snapshot")
    op.drop_column("invoices", "document_sha256")
    op.drop_column("invoices", "document")
