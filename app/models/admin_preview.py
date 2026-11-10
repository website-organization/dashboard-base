from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, LargeBinary, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class AdminPreviewSettings(database.Model):
    __tablename__ = "admin_preview_settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="admin_preview_settings_singleton"),
        CheckConstraint("version > 0", name="admin_preview_settings_version_positive"),
    )
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    version: Mapped[int] = mapped_column()
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
