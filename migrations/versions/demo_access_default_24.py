import sqlalchemy as sa
from alembic import op

revision = "demo_access_default_24"
down_revision = "demo_lifecycle_23"
branch_labels = None
depends_on = None


def upgrade():
    expression = "left(translate(encode(sha256(uuid_send(gen_random_uuid())), 'base64'), '+/', '-_'), 10)"
    op.alter_column("customers", "access_code", existing_type=sa.String(10), existing_nullable=False, server_default=sa.text(expression))


def downgrade():
    op.alter_column("customers", "access_code", existing_type=sa.String(10), existing_nullable=False, server_default=None)
