import sqlalchemy as sa
from alembic import op

revision = "source_resources_43"
down_revision = "website_forms_42"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "website_source_resources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("build_id", sa.Integer(), sa.ForeignKey("website_builds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("resource_key", sa.String(64), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("final_url", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(256), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("build_id", "source_sha256", "resource_key", name="uq_source_resource_snapshot_key"),
    )
    op.create_index("ix_website_source_resources_build_id", "website_source_resources", ["build_id"])


def downgrade():
    op.drop_table("website_source_resources")
