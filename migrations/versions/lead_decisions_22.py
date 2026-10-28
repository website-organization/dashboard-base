import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "lead_decisions_22"
down_revision = "billing_settings_21"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "lead_decisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("freelancer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("target_id", sa.Integer(), sa.ForeignKey("targets.id"), nullable=False),
        sa.Column("before", postgresql.JSONB(), nullable=False),
        sa.Column("after", postgresql.JSONB(), nullable=False),
        sa.Column("undoable", sa.Boolean(), nullable=False),
        sa.Column("undone_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_lead_decisions_freelancer_id", "lead_decisions", ["freelancer_id"])
    op.create_index("ix_lead_decisions_target_id", "lead_decisions", ["target_id"])


def downgrade():
    op.drop_table("lead_decisions")
