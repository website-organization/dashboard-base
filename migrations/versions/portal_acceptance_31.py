import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "portal_acceptance_31"
down_revision = "customer_portal_30"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "portal_acceptances",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.String(8), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("build_id", sa.Integer(), sa.ForeignKey("website_builds.id"), nullable=False, unique=True),
        sa.Column("publication", JSONB(), nullable=False),
        sa.Column("artifact", JSONB(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_portal_acceptances_customer_id", "portal_acceptances", ["customer_id"])


def downgrade():
    op.drop_index("ix_portal_acceptances_customer_id", "portal_acceptances")
    op.drop_table("portal_acceptances")
