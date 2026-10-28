from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class BankAccount(database.Model):
    __tablename__ = "bank_accounts"
    iban: Mapped[str] = mapped_column(String(34), primary_key=True)
    first_date: Mapped[date] = mapped_column(Date)
    checked_through: Mapped[date | None] = mapped_column(Date)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(80))


class BankTransaction(database.Model):
    __tablename__ = "bank_transactions"
    __table_args__ = (UniqueConstraint("account", "signature", "occurrence"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    account: Mapped[str] = mapped_column(ForeignKey("bank_accounts.iban"), index=True)
    signature: Mapped[str] = mapped_column(String(64))
    occurrence: Mapped[int] = mapped_column()
    booking_date: Mapped[date] = mapped_column(Date, index=True)
    value_date: Mapped[date | None] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(3))
    reference: Mapped[str] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSONB)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
