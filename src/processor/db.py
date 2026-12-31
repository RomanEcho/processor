"""Database models and session factory (shared schema with collector)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    Double,
    Integer,
    String,
    Text,
    create_engine,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from processor.config import Config


class Base(DeclarativeBase):
    pass


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    obs_id: Mapped[str] = mapped_column(String(256), unique=True, nullable=False)
    filter: Mapped[str | None] = mapped_column(String(32))
    target_name: Mapped[str | None] = mapped_column(String(256))
    ra_center: Mapped[float | None] = mapped_column(Double)
    dec_center: Mapped[float | None] = mapped_column(Double)
    ra_min: Mapped[float | None] = mapped_column(Double)
    ra_max: Mapped[float | None] = mapped_column(Double)
    dec_min: Mapped[float | None] = mapped_column(Double)
    dec_max: Mapped[float | None] = mapped_column(Double)
    calib_level: Mapped[int | None] = mapped_column(Integer)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer)
    cal_software_version: Mapped[str | None] = mapped_column(String(64))
    mast_uri: Mapped[str | None] = mapped_column(Text)
    s3_uri: Mapped[str | None] = mapped_column(Text)
    download_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    process_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="discovered"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    observation_id: Mapped[int] = mapped_column(Integer, nullable=False)
    x_pixel: Mapped[float] = mapped_column(Double, nullable=False)
    y_pixel: Mapped[float] = mapped_column(Double, nullable=False)
    ra: Mapped[float | None] = mapped_column(Double)
    dec_: Mapped[float | None] = mapped_column("dec_", Double)
    flux: Mapped[float | None] = mapped_column(Double)
    peak: Mapped[float | None] = mapped_column(Double)
    fwhm: Mapped[float | None] = mapped_column(Double)
    sharpness: Mapped[float | None] = mapped_column(Double)
    roundness: Mapped[float | None] = mapped_column(Double)
    mag: Mapped[float | None] = mapped_column(Double)


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    observation_id: Mapped[int | None] = mapped_column(Integer)
    job_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    error_message: Mapped[str | None] = mapped_column(Text)
    worker_id: Mapped[str | None] = mapped_column(String(64))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    parameters: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    progress: Mapped[float | None] = mapped_column(Double)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProcessingHistory(Base):
    __tablename__ = "processing_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    observation_id: Mapped[int] = mapped_column(Integer, nullable=False)
    step: Mapped[str] = mapped_column(String(64), nullable=False)
    software_version: Mapped[str] = mapped_column(String(64), nullable=False)
    parameters: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    input_hash: Mapped[str | None] = mapped_column(String(64))
    output_hash: Mapped[str | None] = mapped_column(String(64))
    duration_seconds: Mapped[float | None] = mapped_column(Double)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )


def make_session(config: Config) -> sessionmaker[Session]:
    engine = create_engine(config.db_url, pool_size=5, pool_pre_ping=True)
    return sessionmaker(bind=engine)


def check_connection(config: Config) -> bool:
    engine = create_engine(config.db_url)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except (OSError, Exception):  # noqa: BLE001
        return False
