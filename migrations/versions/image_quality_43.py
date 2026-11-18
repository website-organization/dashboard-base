import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "image_quality_43"
down_revision = "website_forms_42"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "website_image_quality",
        sa.Column("customer_id", sa.String(8), sa.ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("source_sha256", sa.String(64), primary_key=True),
        sa.Column("policy", sa.Integer(), primary_key=True),
        sa.Column("assessment", postgresql.JSONB(), nullable=False),
        sa.Column("sha256", sa.String(64)),
        sa.Column("content", sa.LargeBinary()),
    )


def downgrade():
    op.drop_table("website_image_quality")
