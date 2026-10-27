import sqlalchemy as sa
from alembic import op

revision = "initial_05"
down_revision = "initial_04"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(op.f("ix_lead_assignments_freelancer_id"), "lead_assignments", ["freelancer_id"], unique=False)
    op.create_table(
        "domains",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.String(length=8), nullable=False),
        sa.Column("hostname", sa.String(length=253), nullable=False),
        sa.Column("dns_ready", sa.Boolean(), nullable=False),
        sa.Column("tls_ready", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_id"),
        sa.UniqueConstraint("hostname"),
    )


def downgrade():
    op.drop_table("domains")
    op.drop_index(op.f("ix_lead_assignments_freelancer_id"), table_name="lead_assignments")
