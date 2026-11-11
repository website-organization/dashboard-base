import sqlalchemy as sa
from alembic import op

revision = "hosting_contract_39"
down_revision = "hosting_resources_38"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("hosting_server_limits_valid", "hosting_servers", type_="check")
    op.drop_column("hosting_servers", "disk_limit_bytes")
    op.drop_column("hosting_servers", "site_limit")
    op.create_check_constraint("hosting_server_version_valid", "hosting_servers", "version > 0")


def downgrade():
    op.drop_constraint("hosting_server_version_valid", "hosting_servers", type_="check")
    op.add_column("hosting_servers", sa.Column("disk_limit_bytes", sa.BigInteger(), nullable=False, server_default="0"))
    op.add_column("hosting_servers", sa.Column("site_limit", sa.Integer(), nullable=False, server_default="1"))
    op.create_check_constraint("hosting_server_limits_valid", "hosting_servers", "disk_limit_bytes >= 0 AND site_limit > 0 AND version > 0")
