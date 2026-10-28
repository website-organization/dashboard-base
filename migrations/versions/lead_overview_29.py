import hashlib
import json

import sqlalchemy as sa
from alembic import op

revision = "lead_overview_29"
down_revision = "admin_inventory_28"
branch_labels = None
depends_on = None
restored_media = "Originalmedien sind freigegeben."


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def rewrite_requests(restore):
    connection = op.get_bind()
    query = sa.text(
        "SELECT b.id, b.review, b.update_request_id, c.slug, t.url, t.media_consent, "
        "u.content, r.content_sha256 FROM website_builds b "
        "JOIN customers c ON c.id=b.customer_id JOIN targets t ON t.id=c.target_id "
        "LEFT JOIN update_requests u ON u.id=b.update_request_id "
        "LEFT JOIN mail_receipts r ON r.update_request_id=u.id"
    )
    for row in connection.execute(query).mappings().all():
        review = row["review"]
        if not isinstance(review, dict) or not isinstance(review.get("request"), str):
            continue
        brief = {"slug": row["slug"], "allowed_directory": "all_websites/" + row["slug"] + "/"}
        if row["update_request_id"] is None:
            brief["source_url"] = row["url"].strip()
            media = row["media_consent"]
        else:
            brief.update(update_request_id=row["update_request_id"], requested_changes=row["content"], message_sha256=row["content_sha256"])
            media = row["media_consent"] or "Keine Medien"
        legacy = {**brief, "media_consent": media}
        previous, following = (brief, legacy) if restore else (legacy, brief)
        if review["request"] == digest(previous):
            connection.execute(
                sa.text("UPDATE website_builds SET review=CAST(:review AS jsonb) WHERE id=:identifier"),
                {"identifier": row["id"], "review": json.dumps({**review, "request": digest(following)})},
            )


def upgrade():
    rewrite_requests(False)
    op.execute('UPDATE lead_decisions SET "before"="before"-\'media_consent\', "after"="after"-\'media_consent\'')
    op.execute("UPDATE mail_deliveries SET context=context-'media_consent' WHERE template='PREVIEW' AND status<>'SENT'")
    op.drop_column("targets", "media_consent")


def downgrade():
    op.add_column("targets", sa.Column("media_consent", sa.Text()))
    connection = op.get_bind()
    connection.execute(sa.text("UPDATE targets SET media_consent=:value WHERE email_approved"), {"value": restored_media})
    rewrite_requests(True)
    for field in ["before", "after"]:
        statement = (
            f'UPDATE lead_decisions SET "{field}"="{field}" || jsonb_build_object(\'media_consent\', '
            f"CASE WHEN (\"{field}\"->>'email_approved')::boolean THEN CAST(:value AS text) ELSE NULL END)"
        )
        connection.execute(sa.text(statement), {"value": restored_media})
    connection.execute(
        sa.text(
            "UPDATE mail_deliveries SET context=context || jsonb_build_object('media_consent',CAST(:value AS text)) "
            "WHERE template='PREVIEW' AND status<>'SENT'"
        ),
        {"value": restored_media},
    )
