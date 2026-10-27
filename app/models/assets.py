from sqlalchemy import ForeignKey, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class WebsiteAsset(database.Model):
    __tablename__ = "website_assets"
    __table_args__ = (UniqueConstraint("build_id", "path", name="uq_website_assets_build_path"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    build_id: Mapped[int] = mapped_column(ForeignKey("website_builds.id", ondelete="CASCADE"), index=True)
    path: Mapped[str] = mapped_column(String(150))
    source_url: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(String(80))
    source_sha256: Mapped[str] = mapped_column(String(64))
    sha256: Mapped[str] = mapped_column(String(64))
    content: Mapped[bytes | None] = mapped_column(LargeBinary)
