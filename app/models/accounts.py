from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class User(database.Model):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    role: Mapped[str] = mapped_column(String(20))
    bootstrap_slot: Mapped[int | None] = mapped_column(unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text)
    password_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary)
    password_nonce: Mapped[bytes | None] = mapped_column(LargeBinary)
    password_tag: Mapped[bytes | None] = mapped_column(LargeBinary)


class AuditLog(database.Model):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(80))
    entity: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
