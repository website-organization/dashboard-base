from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class BillingSettings(database.Model):
    __tablename__ = "billing_settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="billing_settings_singleton"),
        CheckConstraint("version > 0", name="billing_settings_version_positive"),
    )
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    version: Mapped[int] = mapped_column()
    profile: Mapped[dict] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
