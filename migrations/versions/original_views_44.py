import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "original_views_44"
down_revision = "source_resources_43"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "website_original_views",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("build_id", sa.Integer(), sa.ForeignKey("website_builds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("page_index", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("proof", postgresql.JSONB(), nullable=False),
        sa.Column("screenshot_sha256", sa.String(64), nullable=False),
        sa.Column("screenshot", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("build_id", "source_sha256", "page_index", "width", name="uq_original_view_scope"),
    )
    op.create_index("ix_website_original_views_build_id", "website_original_views", ["build_id"])


def downgrade():
    op.drop_table("website_original_views")
