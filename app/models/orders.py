from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class CustomerOrder(database.Model):
    __tablename__ = "customer_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), unique=True)
    billing: Mapped[dict] = mapped_column(JSONB)
    terms_version: Mapped[str] = mapped_column(String(30))
    terms_text: Mapped[str] = mapped_column(Text)
    offer_settings: Mapped[dict | None] = mapped_column(JSONB)
    setup_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("50.00"))
    annual_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("100.00"))
    invoice_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("150.00"))
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
