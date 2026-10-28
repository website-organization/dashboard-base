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
    connection = op.get_bind()
    for identifier in connection.execute(sa.text("SELECT id FROM domains")).scalars():
        connection.execute(
            sa.text("UPDATE domains SET verification_token=:token WHERE id=:id"), {"id": identifier, "token": secrets.token_urlsafe(32)}
        )
    op.alter_column("domains", "verification_token", nullable=False)


def downgrade():
    for name in ["dns_result", "dns_checked_at", "verification_token", "version"]:
        op.drop_column("domains", name)
