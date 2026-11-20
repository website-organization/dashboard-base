from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class WebsitePresentationView(database.Model):
    __tablename__ = "website_presentation_views"
    __table_args__ = (UniqueConstraint("build_id", "capture_sha256", name="uq_presentation_view_capture"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    build_id: Mapped[int] = mapped_column(ForeignKey("website_builds.id", ondelete="CASCADE"), index=True)
    capture_sha256: Mapped[str] = mapped_column(String(64))
    screenshot_sha256: Mapped[str] = mapped_column(String(64))
    proof: Mapped[dict] = mapped_column(JSONB)
    screenshot: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
