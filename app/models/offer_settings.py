from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class OfferSettings(database.Model):
    __tablename__ = "offer_settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="offer_settings_singleton"),
        CheckConstraint("version > 0", name="offer_settings_version_positive"),
        CheckConstraint("setup_amount >= 0 AND annual_amount >= 0 AND setup_amount + annual_amount > 0", name="offer_settings_prices_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    version: Mapped[int] = mapped_column()
    setup_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    annual_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    service_scope: Mapped[str] = mapped_column(Text)
    duration: Mapped[str] = mapped_column(Text)
    payment_terms: Mapped[str] = mapped_column(Text)
    cancellation: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
