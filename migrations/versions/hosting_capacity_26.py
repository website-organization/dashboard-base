import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "hosting_capacity_26"
down_revision = "demo_mail_bridge_25"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "hosting_servers",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False, unique=True),
        sa.Column("ipv4", sa.String(15), nullable=False, unique=True),
        sa.Column("role", sa.String(12), nullable=False),
        sa.Column("disk_limit_bytes", sa.BigInteger(), nullable=False),
        sa.Column("site_limit", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("measurement", postgresql.JSONB()),
        sa.Column("measured_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(80)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("disk_limit_bytes >= 0 AND site_limit > 0 AND version > 0", name="hosting_server_limits_valid"),
        sa.CheckConstraint("role IN ('PRODUCTION', 'PREVIEW')", name="hosting_server_role_valid"),
    )
    op.execute(
        "INSERT INTO hosting_servers(id,position,ipv4,role,disk_limit_bytes,site_limit,active,version) VALUES "
        "('dashboard',0,'31.70.152.194','PREVIEW',0,100,true,1),('server1',1,'213.165.93.96','PRODUCTION',0,100,true,1)"
    )
    op.add_column("customers", sa.Column("hosting_server_id", sa.String(32)))
    op.create_foreign_key("fk_customers_hosting_server_id", "customers", "hosting_servers", ["hosting_server_id"], ["id"])
    op.create_index("ix_customers_hosting_server_id", "customers", ["hosting_server_id"])
    op.execute(
        "UPDATE customers SET hosting_server_id='server1' WHERE live=true OR EXISTS "
        "(SELECT 1 FROM domains WHERE domains.customer_id=customers.id AND domains.active_publication IS NOT NULL)"
    )
    op.create_table(
        "hosting_reservations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.String(8), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("server_id", sa.String(32), sa.ForeignKey("hosting_servers.id"), nullable=False),
        sa.Column("release", sa.String(53), nullable=False),
        sa.Column("artifact_bytes", sa.BigInteger(), nullable=False),
        sa.Column("reserved_bytes", sa.BigInteger(), nullable=False),
        sa.Column("state", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("customer_id", "release", name="hosting_reservation_customer_release_unique"),
        sa.CheckConstraint("artifact_bytes > 0 AND reserved_bytes >= artifact_bytes", name="hosting_reservation_size_valid"),
        sa.CheckConstraint("state IN ('PENDING', 'CONFIRMED', 'RELEASED')", name="hosting_reservation_state_valid"),
    )
    for name in ["customer_id", "server_id", "state"]:
        op.create_index("ix_hosting_reservations_" + name, "hosting_reservations", [name])


def downgrade():
    op.drop_table("hosting_reservations")
    op.drop_index("ix_customers_hosting_server_id", table_name="customers")
    op.drop_constraint("fk_customers_hosting_server_id", "customers", type_="foreignkey")
    op.drop_column("customers", "hosting_server_id")
    op.drop_table("hosting_servers")
