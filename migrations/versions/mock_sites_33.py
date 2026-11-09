import sqlalchemy as sa
from alembic import op

revision = "mock_sites_33"
down_revision = "preview_ticket_32"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mock_sites",
        sa.Column("slug", sa.String(63), primary_key=True),
        sa.Column("target_id", sa.Integer(), sa.ForeignKey("targets.id"), nullable=False, unique=True),
        sa.Column("freelancer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("verification_token", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_mock_sites_freelancer_id", "mock_sites", ["freelancer_id"])


def downgrade():
    op.drop_index("ix_mock_sites_freelancer_id", "mock_sites")
    op.drop_table("mock_sites")
