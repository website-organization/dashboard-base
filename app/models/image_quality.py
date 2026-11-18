from sqlalchemy import ForeignKey, LargeBinary, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class WebsiteImageQuality(database.Model):
    __tablename__ = "website_image_quality"
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True)
    source_sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    policy: Mapped[int] = mapped_column(primary_key=True)
    assessment: Mapped[dict] = mapped_column(JSONB)
    sha256: Mapped[str | None] = mapped_column(String(64))
    content: Mapped[bytes | None] = mapped_column(LargeBinary)
