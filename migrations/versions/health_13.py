import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "health_13"
down_revision = "assets_12"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "website_health",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("commit_sha", sa.String(40), nullable=False),
        sa.Column("release_sequence", sa.BigInteger(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("result", postgresql.JSONB(), nullable=False),
        sa.UniqueConstraint("slug", "mode", name="uq_website_health_slug_mode"),
    )
    op.create_index("ix_website_health_slug", "website_health", ["slug"])


def downgrade():
    op.drop_table("website_health")
