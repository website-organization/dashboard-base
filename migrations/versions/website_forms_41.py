import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "website_forms_41"
down_revision = "mock_freelancer_40"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "website_form_backends",
        sa.Column("build_id", sa.Integer(), sa.ForeignKey("website_builds.id"), primary_key=True),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("contracts", postgresql.JSONB(), nullable=False),
        sa.Column("preview_recipient", sa.String(254), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
    )
    op.create_table(
        "website_form_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("backend_id", sa.Integer(), sa.ForeignKey("website_form_backends.build_id"), nullable=False),
        sa.Column("form_key", sa.String(64), nullable=False),
        sa.Column("nonce", sa.String(64), nullable=False, unique=True),
        sa.Column("fields", postgresql.JSONB(), nullable=False),
        sa.Column("recipient", sa.String(254), nullable=False),
        sa.Column("sender", sa.String(254)),
        sa.Column("subject", sa.Text()),
        sa.Column("message_id", sa.String(180), unique=True),
        sa.Column("content", sa.LargeBinary()),
        sa.Column("content_sha256", sa.String(64)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("provider_draft_id", sa.String(160)),
        sa.Column("provider_message_id", sa.String(160)),
        sa.Column("attempted_at", sa.DateTime(timezone=True)),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(80)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_website_form_messages_backend_id", "website_form_messages", ["backend_id"])
    op.create_index("ix_website_form_messages_status", "website_form_messages", ["status"])


def downgrade():
    op.drop_table("website_form_messages")
    op.drop_table("website_form_backends")
