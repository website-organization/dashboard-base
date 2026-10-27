import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "initial_07"
down_revision = "initial_06"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "website_builds",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.String(length=8), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("commit_sha", sa.String(length=40), nullable=True),
        sa.Column("review", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_website_builds_customer_id"), "website_builds", ["customer_id"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_website_builds_customer_id"), table_name="website_builds")
    op.drop_table("website_builds")
