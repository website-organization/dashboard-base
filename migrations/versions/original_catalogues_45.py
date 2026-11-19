import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "original_catalogues_45"
down_revision = "original_views_44"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "website_original_catalogues",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("build_id", sa.Integer(), sa.ForeignKey("website_builds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("catalogue_sha256", sa.String(64), nullable=False),
        sa.Column("catalogue", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("build_id", "catalogue_sha256", name="uq_original_catalogue_scope"),
    )
    op.create_index("ix_website_original_catalogues_build_id", "website_original_catalogues", ["build_id"])


def downgrade():
    op.drop_table("website_original_catalogues")
