import hashlib
import secrets

import sqlalchemy as sa
from alembic import op

revision = "demo_lifecycle_23"
down_revision = "lead_decisions_22"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("customers", sa.Column("access_code", sa.String(10)))
    for name in ["demo_first_published_at", "demo_expires_at", "demo_retired_at"]:
        op.add_column("customers", sa.Column(name, sa.DateTime(timezone=True)))
    connection = op.get_bind()
    used = set()
    for identifier in connection.execute(sa.text("SELECT id FROM customers ORDER BY id")).scalars():
        code = secrets.token_urlsafe(8)[:10]
        while code in used:
            code = secrets.token_urlsafe(8)[:10]
        used.add(code)
        connection.execute(sa.text("UPDATE customers SET access_code=:code WHERE id=:id"), {"code": code, "id": identifier})
    op.alter_column("customers", "access_code", nullable=False)
    op.create_unique_constraint("uq_customers_access_code", "customers", ["access_code"])
    op.add_column("mail_receipts", sa.Column("authorization_digest", sa.String(64)))
    records = connection.execute(sa.text("SELECT id,customer_id FROM mail_receipts WHERE status='ACCEPTED' AND customer_id IS NOT NULL"))
    for identifier, customer_id in records:
        connection.execute(
            sa.text("UPDATE mail_receipts SET authorization_digest=:digest WHERE id=:id"),
            {"digest": hashlib.sha256(customer_id.encode()).hexdigest(), "id": identifier},
        )


def downgrade():
    op.drop_column("mail_receipts", "authorization_digest")
    op.drop_constraint("uq_customers_access_code", "customers", type_="unique")
    for name in ["demo_retired_at", "demo_expires_at", "demo_first_published_at", "access_code"]:
        op.drop_column("customers", name)
