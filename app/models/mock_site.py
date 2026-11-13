from datetime import datetime
from secrets import token_urlsafe

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class MockSite(database.Model):
    __tablename__ = "mock_sites"
    slug: Mapped[str] = mapped_column(String(63), primary_key=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("targets.id"), unique=True)
    freelancer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    verification_token: Mapped[str] = mapped_column(String(64), default=lambda: token_urlsafe(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
