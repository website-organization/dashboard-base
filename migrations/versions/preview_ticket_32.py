import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "preview_ticket_32"
down_revision = "portal_acceptance_31"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "preview_tickets",
        sa.Column("nonce_digest", sa.String(64), primary_key=True),
        sa.Column("customer_id", sa.String(8), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("publication", JSONB(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_preview_tickets_customer_id", "preview_tickets", ["customer_id"])
    op.create_index("ix_preview_tickets_expires_at", "preview_tickets", ["expires_at"])


def downgrade():
    op.drop_index("ix_preview_tickets_expires_at", "preview_tickets")
    op.drop_index("ix_preview_tickets_customer_id", "preview_tickets")
    op.drop_table("preview_tickets")
