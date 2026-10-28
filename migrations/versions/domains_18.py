import secrets

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "domains_18"
down_revision = "payments_17"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("domains", sa.Column("version", sa.Integer(), server_default="1", nullable=False))
    op.add_column("domains", sa.Column("verification_token", sa.String(64)))
    op.add_column("domains", sa.Column("dns_checked_at", sa.DateTime(timezone=True)))
    op.add_column("domains", sa.Column("dns_result", JSONB()))
    op.add_column("domains", sa.Column("publish_generation", sa.BigInteger(), server_default="0", nullable=False))
    op.add_column("domains", sa.Column("publish_request", JSONB()))
    op.add_column("domains", sa.Column("publish_state", sa.String(30), server_default="NOT_REQUESTED", nullable=False))
    op.add_column("domains", sa.Column("publish_commit", sa.String(40)))
    op.add_column("domains", sa.Column("publish_receipt", JSONB()))
    op.add_column("domains", sa.Column("publish_error", sa.String(80)))
    op.add_column("domains", sa.Column("active_publication", JSONB()))
    op.add_column("domains", sa.Column("tls_checked_at", sa.DateTime(timezone=True)))
    connection = op.get_bind()
    for identifier in connection.execute(sa.text("SELECT id FROM domains")).scalars():
        connection.execute(
            sa.text("UPDATE domains SET verification_token=:token WHERE id=:id"), {"id": identifier, "token": secrets.token_urlsafe(32)}
        )
    op.alter_column("domains", "verification_token", nullable=False)


def downgrade():
    for name in [
        "tls_checked_at",
        "active_publication",
        "publish_error",
        "publish_receipt",
        "publish_commit",
        "publish_state",
        "publish_request",
        "publish_generation",
        "dns_result",
        "dns_checked_at",
        "verification_token",
        "version",
    ]:
        op.drop_column("domains", name)
