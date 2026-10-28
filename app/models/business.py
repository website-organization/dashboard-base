from datetime import datetime
from decimal import Decimal
from secrets import token_urlsafe

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class WebsiteBuild(database.Model):
    __tablename__ = "website_builds"
    __table_args__ = (UniqueConstraint("update_request_id", name="uq_website_build_update_request"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    commit_sha: Mapped[str | None] = mapped_column(String(40))
    review: Mapped[dict | None] = mapped_column(JSONB)
    update_request_id: Mapped[int | None] = mapped_column(ForeignKey("update_requests.id", name="fk_website_build_update_request"))


class Invoice(database.Model):
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), unique=True)
    reference: Mapped[str] = mapped_column(String(40), unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("150.00"))
    status: Mapped[str] = mapped_column(String(20), default="OPEN")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    document: Mapped[bytes | None] = mapped_column(LargeBinary)
    document_sha256: Mapped[str | None] = mapped_column(String(64))
    snapshot: Mapped[dict | None] = mapped_column(JSONB)
    received_amount: Mapped[Decimal] = mapped_column(Numeric(24, 2), default=Decimal("0.00"), server_default="0")
    payment_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Payment(database.Model):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    bank_transaction_id: Mapped[str] = mapped_column(
        String(160), ForeignKey("bank_transactions.id", name="fk_payments_bank_transaction_id"), unique=True
    )
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(3), default="EUR", server_default="EUR")
    reference: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="UNMATCHED")
    reverses_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id"))
    assignment_source: Mapped[str] = mapped_column(String(20), default="NONE", server_default="NONE")
    review_reason: Mapped[str | None] = mapped_column(String(80))
    version: Mapped[int] = mapped_column(default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PaymentReview(database.Model):
    __tablename__ = "payment_reviews"
    __table_args__ = (UniqueConstraint("payment_id", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id"), index=True)
    previous_invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"))
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"))
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Domain(database.Model):
    __tablename__ = "domains"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), unique=True)
    hostname: Mapped[str] = mapped_column(String(253), unique=True)
    dns_ready: Mapped[bool] = mapped_column(Boolean, default=False)
    tls_ready: Mapped[bool] = mapped_column(Boolean, default=False)
    version: Mapped[int] = mapped_column(default=1, server_default="1")
    verification_token: Mapped[str] = mapped_column(String(64), default=token_urlsafe)
    dns_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dns_result: Mapped[dict | None] = mapped_column(JSONB)
    publish_generation: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    publish_request: Mapped[dict | None] = mapped_column(JSONB)
    publish_state: Mapped[str] = mapped_column(String(30), default="NOT_REQUESTED", server_default="NOT_REQUESTED")
    publish_commit: Mapped[str | None] = mapped_column(String(40))
    publish_receipt: Mapped[dict | None] = mapped_column(JSONB)
    publish_error: Mapped[str | None] = mapped_column(String(80))
    active_publication: Mapped[dict | None] = mapped_column(JSONB)
    tls_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    live_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UpdateRequest(database.Model):
    __tablename__ = "update_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"))
    message_id: Mapped[str] = mapped_column(String(180), unique=True)
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="PENDING")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(80))
