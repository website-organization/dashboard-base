from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, LargeBinary, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class WebsiteBuild(database.Model):
    __tablename__ = "website_builds"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    commit_sha: Mapped[str | None] = mapped_column(String(40))
    review: Mapped[dict | None] = mapped_column(JSONB)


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


class Payment(database.Model):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    bank_transaction_id: Mapped[str] = mapped_column(String(160), unique=True)
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    reference: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="UNMATCHED")
    reverses_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id"))


class Domain(database.Model):
    __tablename__ = "domains"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), unique=True)
    hostname: Mapped[str] = mapped_column(String(253), unique=True)
    dns_ready: Mapped[bool] = mapped_column(Boolean, default=False)
    tls_ready: Mapped[bool] = mapped_column(Boolean, default=False)


class UpdateRequest(database.Model):
    __tablename__ = "update_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"))
    message_id: Mapped[str] = mapped_column(String(180), unique=True)
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="PENDING")
