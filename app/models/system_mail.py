from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, LargeBinary, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class HostingAlert(database.Model):
    __tablename__ = "hosting_alerts"
    __table_args__ = (CheckConstraint("id = 1 AND episode >= 0", name="hosting_alert_singleton"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    episode: Mapped[int] = mapped_column(default=0)


class SystemMail(database.Model):
    __tablename__ = "system_mails"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_key: Mapped[str] = mapped_column(String(160), unique=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("hosting_alerts.id"))
    episode: Mapped[int] = mapped_column()
    snapshot: Mapped[list] = mapped_column(JSONB)
    message: Mapped[str] = mapped_column(Text)
    recipient: Mapped[str] = mapped_column(String(254))
    subject: Mapped[str] = mapped_column(Text)
    sender: Mapped[str | None] = mapped_column(String(254))
    message_id: Mapped[str | None] = mapped_column(String(180), unique=True)
    content: Mapped[bytes | None] = mapped_column(LargeBinary)
    content_sha256: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="QUEUED", index=True)
    provider_draft_id: Mapped[str | None] = mapped_column(String(160))
    provider_message_id: Mapped[str | None] = mapped_column(String(160))
    attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
