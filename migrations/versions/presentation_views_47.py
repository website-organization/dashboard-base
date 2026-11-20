import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "presentation_views_47"
down_revision = "rebuild_plans_46"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "website_presentation_views",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("build_id", sa.Integer(), sa.ForeignKey("website_builds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("capture_sha256", sa.String(64), nullable=False),
        sa.Column("screenshot_sha256", sa.String(64), nullable=False),
        sa.Column("proof", postgresql.JSONB(), nullable=False),
        sa.Column("screenshot", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("build_id", "capture_sha256", name="uq_presentation_view_capture"),
    )
    op.create_index("ix_website_presentation_views_build_id", "website_presentation_views", ["build_id"])


def downgrade():
    op.drop_table("website_presentation_views")
