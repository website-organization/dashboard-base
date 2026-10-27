import sqlalchemy as sa
from alembic import op

revision = "initial_02"
down_revision = "initial_01"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "targets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("contact_person", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("phone_number", sa.Text(), nullable=False),
        sa.Column("telephone_status", sa.String(length=24), nullable=False),
        sa.Column("email_approved", sa.Boolean(), nullable=False),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("media_consent", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_targets_telephone_status"), "targets", ["telephone_status"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_targets_telephone_status"), table_name="targets")
    op.drop_table("targets")
