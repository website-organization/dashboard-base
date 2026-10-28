from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.customer_identity import customer_code_default, new_customer_code
from app.database import database


class Target(database.Model):
    __tablename__ = "targets"
    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(Text)
    contact_person: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    phone_number: Mapped[str] = mapped_column(Text)
    telephone_status: Mapped[str] = mapped_column(String(24), default="NOT_CALLED", index=True)
    email_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    media_consent: Mapped[str | None] = mapped_column(Text)


class LeadAssignment(database.Model):
    __tablename__ = "lead_assignments"
    id: Mapped[int] = mapped_column(primary_key=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("targets.id"), unique=True)
    freelancer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Customer(database.Model):
    __tablename__ = "customers"
    __table_args__ = (UniqueConstraint("access_code", name="uq_customers_access_code"),)
    id: Mapped[str] = mapped_column(String(8), primary_key=True)
    access_code: Mapped[str] = mapped_column(String(10), default=new_customer_code, server_default=text(customer_code_default))
    target_id: Mapped[int] = mapped_column(ForeignKey("targets.id"), unique=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    preview_status: Mapped[str] = mapped_column(String(20), default="PENDING")
    order_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    terms_version: Mapped[str | None] = mapped_column(String(30))
    live: Mapped[bool] = mapped_column(Boolean, default=False)
    demo_first_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    demo_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    demo_retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hosting_server_id: Mapped[str | None] = mapped_column(ForeignKey("hosting_servers.id", name="fk_customers_hosting_server_id"), index=True)
