import sqlalchemy as sa
from alembic import op

revision = "admin_preview_36"
down_revision = "mock_browser_35"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "admin_preview_settings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("ciphertext", sa.LargeBinary(), nullable=False),
        sa.Column("nonce", sa.LargeBinary(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("id = 1", name="admin_preview_settings_singleton"),
        sa.CheckConstraint("version > 0", name="admin_preview_settings_version_positive"),
    )


def downgrade():
    op.drop_table("admin_preview_settings")
