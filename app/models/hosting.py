from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import database


class HostingServer(database.Model):
    __tablename__ = "hosting_servers"
    __mapper_args__ = {"eager_defaults": False}
    __table_args__ = (
        CheckConstraint("disk_limit_bytes >= 0 AND site_limit > 0 AND version > 0", name="hosting_server_limits_valid"),
        CheckConstraint("role != 'PRODUCTION' OR ipv4 != '31.70.152.194'", name="hosting_production_separate"),
        CheckConstraint("role IN ('PRODUCTION', 'PREVIEW')", name="hosting_server_role_valid"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    position: Mapped[int] = mapped_column(unique=True)
    ipv4: Mapped[str] = mapped_column(String(15), unique=True)
    role: Mapped[str] = mapped_column(String(12), default="PRODUCTION")
    legacy_disk_limit_bytes: Mapped[int] = mapped_column("disk_limit_bytes", BigInteger, deferred=True, server_default="0")
    legacy_site_limit: Mapped[int] = mapped_column("site_limit", deferred=True, server_default="1")
    bandwidth_ceiling_bps: Mapped[int | None] = mapped_column(BigInteger)
    bandwidth_source: Mapped[str | None] = mapped_column(String(253))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(default=1)
    measurement: Mapped[dict | None] = mapped_column(JSONB)
    measured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class HostingReservation(database.Model):
    __tablename__ = "hosting_reservations"
    __table_args__ = (
        UniqueConstraint("customer_id", "release", name="hosting_reservation_customer_release_unique"),
        CheckConstraint("artifact_bytes > 0 AND reserved_bytes >= artifact_bytes", name="hosting_reservation_size_valid"),
        CheckConstraint("state IN ('PENDING', 'CONFIRMED', 'RELEASED')", name="hosting_reservation_state_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    server_id: Mapped[str] = mapped_column(ForeignKey("hosting_servers.id"), index=True)
    release: Mapped[str] = mapped_column(String(53))
    artifact_bytes: Mapped[int] = mapped_column(BigInteger)
    reserved_bytes: Mapped[int] = mapped_column(BigInteger)
    state: Mapped[str] = mapped_column(String(12), default="PENDING", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    authorized_generation: Mapped[int | None] = mapped_column()


class HostingSample(database.Model):
    __tablename__ = "hosting_samples"
    __table_args__ = (UniqueConstraint("server_id", "observed_at", name="hosting_sample_time_unique"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    server_id: Mapped[str] = mapped_column(ForeignKey("hosting_servers.id"), index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    value: Mapped[dict] = mapped_column(JSONB)
