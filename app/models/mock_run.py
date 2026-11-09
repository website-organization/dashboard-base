from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, LargeBinary, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class MockRun(database.Model):
    __tablename__ = "mock_runs"
    __table_args__ = (
        CheckConstraint(
            "(status IN ('QUEUED', 'RUNNING', 'RESETTING') AND active_slot IS NOT NULL AND active_slot = 1) "
            "OR (status IN ('PASSED', 'FAILED') AND active_slot IS NULL)",
            name="mock_runs_active_status",
        ),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    request_key: Mapped[str] = mapped_column(String(32), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="QUEUED")
    active_slot: Mapped[int | None] = mapped_column(unique=True, default=1)
    stage: Mapped[str] = mapped_column(String(40), default="PREPARE")
    report: Mapped[dict] = mapped_column(JSONB, default=dict)
    error: Mapped[str | None] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MockRunSite(database.Model):
    __tablename__ = "mock_run_sites"
    __table_args__ = (UniqueConstraint("run_id", "slug", name="mock_run_sites_owned_slug"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("mock_runs.id"), index=True)
    slug: Mapped[str] = mapped_column(ForeignKey("mock_sites.slug"))
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), unique=True)
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"), unique=True)
    transaction_id: Mapped[str | None] = mapped_column(ForeignKey("bank_transactions.id"), unique=True)
    invoice_message: Mapped[bytes | None] = mapped_column(LargeBinary)
    invoice_message_sha256: Mapped[str | None] = mapped_column(String(64))
    stage: Mapped[str] = mapped_column(String(40), default="PREPARE")
    report: Mapped[dict] = mapped_column(JSONB, default=dict)


class MockBrowserTask(database.Model):
    __tablename__ = "mock_browser_tasks"
    __table_args__ = (UniqueConstraint("case_id", "operation", "version", name="mock_browser_tasks_step"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("mock_run_sites.id"), index=True)
    operation: Mapped[str] = mapped_column(String(30))
    version: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    proof: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
