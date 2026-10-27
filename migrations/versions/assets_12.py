import sqlalchemy as sa
from alembic import op

revision = "assets_12"
down_revision = "invoices_11"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "website_assets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("build_id", sa.Integer(), sa.ForeignKey("website_builds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("path", sa.String(150), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(80), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=True),
        sa.UniqueConstraint("build_id", "path", name="uq_website_assets_build_path"),
    )
    op.create_index("ix_website_assets_build_id", "website_assets", ["build_id"])


def downgrade():
    op.drop_table("website_assets")
