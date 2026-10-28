from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class Mailbox(database.Model):
    __tablename__ = "mailboxes"
    account: Mapped[str] = mapped_column(String(254), primary_key=True)
    history_id: Mapped[str] = mapped_column(String(32))
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    page_token: Mapped[str | None] = mapped_column(Text)
    full_sync_history: Mapped[str | None] = mapped_column(String(32))
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(80))


class MailReceipt(database.Model):
    __tablename__ = "mail_receipts"
    __table_args__ = (UniqueConstraint("account", "provider_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    account: Mapped[str] = mapped_column(ForeignKey("mailboxes.account"))
    provider_id: Mapped[str] = mapped_column(String(160))
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"))
    update_request_id: Mapped[int | None] = mapped_column(ForeignKey("update_requests.id"), unique=True)
    status: Mapped[str] = mapped_column(String(24), index=True)
    reason: Mapped[str | None] = mapped_column(String(80))
    sender: Mapped[str | None] = mapped_column(String(254))
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content_sha256: Mapped[str | None] = mapped_column(String(64))
    authorization_digest: Mapped[str | None] = mapped_column(String(64))
    content: Mapped[bytes | None] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
