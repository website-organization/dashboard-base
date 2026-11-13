from alembic import op

from migrations.live_events_sql import install_notifications, remove_notifications

revision = "live_events_41"
down_revision = "mock_freelancer_40"
branch_labels = None
depends_on = None


def upgrade():
    install_notifications(op.get_bind())


def downgrade():
    remove_notifications(op.get_bind())
