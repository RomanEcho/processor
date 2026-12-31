"""Configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Config:
    db_host: str = field(default_factory=lambda: os.environ.get("DB_HOST", "localhost"))
    db_port: int = field(default_factory=lambda: int(os.environ.get("DB_PORT", "5432")))
    db_name: str = field(default_factory=lambda: os.environ.get("DB_NAME", "romanecho"))
    db_user: str = field(default_factory=lambda: os.environ.get("DB_USER", "romanecho"))
    db_password: str = field(default_factory=lambda: os.environ.get("DB_PASSWORD", ""))
    spool_dir: str = field(
        default_factory=lambda: os.environ.get("SPOOL_DIR", "/data/spool")
    )
    s3_endpoint: str = field(
        default_factory=lambda: os.environ.get(
            "S3_ENDPOINT", "https://nbg1.your-objectstorage.com"
        )
    )
    s3_bucket: str = field(
        default_factory=lambda: os.environ.get("S3_BUCKET", "romanecho")
    )
    s3_access_key: str = field(
        default_factory=lambda: os.environ.get("S3_ACCESS_KEY", "")
    )
    s3_secret_key: str = field(
        default_factory=lambda: os.environ.get("S3_SECRET_KEY", "")
    )
    fwhm: float = field(default_factory=lambda: float(os.environ.get("FWHM", "3.0")))
    detection_sigma: float = field(
        default_factory=lambda: float(os.environ.get("DETECTION_SIGMA", "5.0"))
    )

    @property
    def db_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )
