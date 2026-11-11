import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "hosting_resources_38"
down_revision = "job_history_37"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("hosting_servers", sa.Column("bandwidth_ceiling_bps", sa.BigInteger(), nullable=True))
    op.add_column("hosting_servers", sa.Column("bandwidth_source", sa.String(253), nullable=True))
    op.execute(
        "UPDATE hosting_servers SET bandwidth_ceiling_bps=1000000000,bandwidth_source='https://www.ionos.de/server/vps' "
        "WHERE id='server1' AND ipv4='213.165.93.96' AND role='PRODUCTION'"
    )
    op.alter_column("hosting_servers", "disk_limit_bytes", server_default="0")
    op.alter_column("hosting_servers", "site_limit", server_default="1")
    op.create_check_constraint("hosting_production_separate", "hosting_servers", "role != 'PRODUCTION' OR ipv4 != '31.70.152.194'")
    op.create_table(
        "hosting_samples",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("server_id", sa.String(32), sa.ForeignKey("hosting_servers.id"), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("value", JSONB(), nullable=False),
        sa.UniqueConstraint("server_id", "observed_at", name="hosting_sample_time_unique"),
    )
    op.create_index("ix_hosting_samples_server_id", "hosting_samples", ["server_id"])
    op.create_index("ix_hosting_samples_observed_at", "hosting_samples", ["observed_at"])


def downgrade():
    op.drop_table("hosting_samples")
    op.alter_column("hosting_servers", "disk_limit_bytes", server_default=None)
    op.alter_column("hosting_servers", "site_limit", server_default=None)
    op.drop_constraint("hosting_production_separate", "hosting_servers", type_="check")
    op.drop_column("hosting_servers", "bandwidth_source")
    op.drop_column("hosting_servers", "bandwidth_ceiling_bps")
