from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class PortalRequest(database.Model):
    __tablename__ = "portal_requests"
    __table_args__ = (UniqueConstraint("customer_id", "request_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    update_request_id: Mapped[int] = mapped_column(ForeignKey("update_requests.id"), unique=True)
    request_key: Mapped[str] = mapped_column(String(64))
    prompt: Mapped[str] = mapped_column(Text)
    content_sha256: Mapped[str] = mapped_column(String(64))
    question: Mapped[str | None] = mapped_column(String(600))
    reply_to_id: Mapped[int | None] = mapped_column(ForeignKey("portal_requests.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PortalUpload(database.Model):
    __tablename__ = "portal_uploads"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("portal_requests.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(150))
    content_type: Mapped[str] = mapped_column(String(80))
    sha256: Mapped[str] = mapped_column(String(64))
    content: Mapped[bytes] = mapped_column(LargeBinary)
    extracted_text: Mapped[str | None] = mapped_column(Text)


class CustomerSubscription(database.Model):
    __tablename__ = "customer_subscriptions"
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"), unique=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    paid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PortalLoginLimit(database.Model):
    __tablename__ = "portal_login_limits"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(default=0)
