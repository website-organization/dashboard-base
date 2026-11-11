import sqlalchemy as sa
from alembic import op

revision = "job_history_37"
down_revision = "admin_preview_36"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("jobs", sa.Column("run_sequence", sa.Integer(), nullable=False, server_default="0"))
    for name in ["created_at", "queued_at", "started_at", "finished_at"]:
        op.add_column("jobs", sa.Column(name, sa.DateTime(timezone=True), nullable=True))
    op.add_column("jobs", sa.Column("wait_reason", sa.String(80), nullable=True))
    op.create_table(
        "job_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result", sa.String(30), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("legacy", sa.Boolean(), nullable=False, server_default="false"),
        sa.UniqueConstraint("job_id", "number"),
    )
    op.create_index("ix_job_attempts_job_id", "job_attempts", ["job_id"])
    restore_logged_attempts()
    for name in ["created_at", "queued_at"]:
        op.alter_column("jobs", name, server_default=sa.func.now())


def restore_logged_attempts():
    connection = op.get_bind()
    table = sa.table("job_attempts", *[sa.column(name) for name in ["job_id", "number", "started_at", "ended_at", "result", "error", "legacy"]])
    for job in connection.execute(sa.text("SELECT id,status,last_error FROM jobs ORDER BY id")).mappings():
        logs = connection.execute(sa.text("SELECT event,created_at FROM job_logs WHERE job_id=:id ORDER BY id"), {"id": job["id"]}).all()
        attempts, current, queued, finished, wait = [], None, None, None, None
        for event, at in logs:
            if event.startswith("STARTED:"):
                if current and current["ended_at"] is None:
                    current["result"] = "INTERRUPTED"
                current = dict(job_id=job["id"], number=len(attempts) + 1, started_at=at, ended_at=None, result="RUNNING", error=None, legacy=True)
                attempts.append(current)
            kind, _, detail = event.partition(":")
            if kind in {"DONE", "FAILED", "CANCELLED", "PENDING", "DEFERRED"}:
                result = "FAILED" if kind == "PENDING" else kind
                if current and current["ended_at"] is None:
                    current.update(ended_at=at, result=result, error=detail or None)
                if kind in {"PENDING", "DEFERRED"}:
                    queued, wait = at, detail or None
                else:
                    finished = at
            elif event in {"RETRY_REQUESTED", "ADMIN_DEMO_RETRY_REQUESTED", "CONSENT_RESTORED", "MOCK_RESET_RECOVERED"}:
                queued, finished, wait = at, None, None
        if current and current["ended_at"] is None and job["status"] != "RUNNING":
            current.update(result="UNKNOWN", error=job["last_error"])
        if attempts:
            connection.execute(table.insert(), attempts)
        connection.execute(
            sa.text(
                "UPDATE jobs SET run_sequence=:sequence,created_at=:created,queued_at=:queued,"
                "started_at=:started,finished_at=:finished,wait_reason=:wait WHERE id=:id"
            ),
            {
                "id": job["id"],
                "sequence": len(attempts),
                "created": logs[0][1] if logs else None,
                "queued": queued,
                "started": current["started_at"] if current else None,
                "finished": finished if job["status"] in {"DONE", "FAILED", "CANCELLED"} else None,
                "wait": wait,
            },
        )


def downgrade():
    op.drop_table("job_attempts")
    for name in ["wait_reason", "finished_at", "started_at", "queued_at", "created_at", "run_sequence"]:
        op.drop_column("jobs", name)
