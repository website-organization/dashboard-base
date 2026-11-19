import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "rebuild_plans_46"
down_revision = "original_catalogues_45"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "website_rebuild_plans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("build_id", sa.Integer(), sa.ForeignKey("website_builds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("page_index", sa.Integer(), nullable=False),
        sa.Column("input_sha256", sa.String(64), nullable=False),
        sa.Column("record_sha256", sa.String(64), nullable=False),
        sa.Column("record", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("build_id", "input_sha256", name="uq_rebuild_plan_input"),
    )
    op.create_index("ix_website_rebuild_plans_build_id", "website_rebuild_plans", ["build_id"])


def downgrade():
    op.drop_table("website_rebuild_plans")
