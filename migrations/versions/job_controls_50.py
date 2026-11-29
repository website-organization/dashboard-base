import sqlalchemy as sa
from alembic import op

revision = "job_controls_50"
down_revision = "build_artifacts_49"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("jobs", sa.Column("paused", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("jobs", sa.Column("data_cleaned", sa.Boolean(), nullable=True))
    op.execute("UPDATE jobs SET data_cleaned=false WHERE kind IN ('BUILD','PREVIEW','UPDATE')")


def downgrade():
    op.drop_column("jobs", "data_cleaned")
    op.drop_column("jobs", "paused")
