import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from app.job_report_compaction import compact_report, compact_summary

revision = "compact_reports_54"
down_revision = "runtime_sessions_53"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    reports = sa.table("job_reports", sa.column("build_id", sa.Integer), sa.column("summary", JSONB), sa.column("report", JSONB))
    identifiers = connection.execute(
        sa.text(
            "SELECT DISTINCT r.build_id FROM job_reports r JOIN website_builds b ON b.id = r.build_id "
            "JOIN jobs j ON ((j.kind IN ('BUILD', 'PREVIEW') AND j.payload->>'build_id' = b.id::text) "
            "OR (j.kind = 'UPDATE' AND j.payload->>'update_request_id' = b.update_request_id::text)) "
            "WHERE j.report_deleted_at IS NOT NULL "
            "AND NOT EXISTS (SELECT 1 FROM jobs active WHERE active.status IN ('PENDING', 'RUNNING') "
            "AND ((active.kind IN ('BUILD', 'PREVIEW') AND active.payload->>'build_id' = b.id::text) "
            "OR (active.kind = 'UPDATE' AND active.payload->>'update_request_id' = b.update_request_id::text)))"
        )
    ).scalars()
    for identifier in list(identifiers):
        row = connection.execute(sa.select(reports).where(reports.c.build_id == identifier).with_for_update()).mappings().one()
        connection.execute(
            reports.update()
            .where(reports.c.build_id == identifier)
            .values(summary=compact_summary(row["summary"]), report=compact_report(row["report"]))
        )


def downgrade():
    pass
