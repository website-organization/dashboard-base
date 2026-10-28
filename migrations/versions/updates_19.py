import sqlalchemy as sa
from alembic import op

revision = "updates_19"
down_revision = "domains_18"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("website_builds", sa.Column("update_request_id", sa.Integer()))
    op.create_foreign_key("fk_website_build_update_request", "website_builds", "update_requests", ["update_request_id"], ["id"])
    op.create_unique_constraint("uq_website_build_update_request", "website_builds", ["update_request_id"])
    op.add_column("update_requests", sa.Column("started_at", sa.DateTime(timezone=True)))
    op.add_column("update_requests", sa.Column("last_error", sa.String(80)))
    connection = op.get_bind()
    identifiers = connection.execute(
        sa.text(
            "SELECT u.id FROM update_requests u JOIN mail_receipts m ON m.update_request_id=u.id WHERE m.status='ACCEPTED' AND u.status='PENDING'"
        )
    ).scalars()
    for identifier in identifiers:
        connection.execute(
            sa.text(
                "INSERT INTO jobs (kind,deduplication_key,payload,status,attempts,available_at) "
                "VALUES ('UPDATE',:key,CAST(:payload AS jsonb),'PENDING',0,now()) ON CONFLICT (deduplication_key) DO NOTHING"
            ),
            {"key": f"mail-update:{identifier}", "payload": '{"update_request_id":' + str(identifier) + "}"},
        )


def downgrade():
    op.drop_column("update_requests", "last_error")
    op.drop_column("update_requests", "started_at")
    op.drop_constraint("uq_website_build_update_request", "website_builds", type_="unique")
    op.drop_constraint("fk_website_build_update_request", "website_builds", type_="foreignkey")
    op.drop_column("website_builds", "update_request_id")
