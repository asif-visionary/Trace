"""Application configuration for Trace backend."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve repository root: backend/app/core/config.py -> Trace/
CORE_DIR = Path(__file__).resolve().parent
APP_DIR = CORE_DIR.parent
BACKEND_DIR = APP_DIR.parent
ROOT_DIR = BACKEND_DIR.parent

load_dotenv(ROOT_DIR / ".env")


class Settings:
    """Centralized path and runtime settings using pathlib."""

    APP_NAME: str = "Trace Investigation Engine"
    APP_VERSION: str = "1.0.0"

    ROOT_DIR: Path = ROOT_DIR
    BACKEND_DIR: Path = BACKEND_DIR
    APP_DIR: Path = APP_DIR
    DATA_DIR: Path = APP_DIR / "data"
    SCENARIO_A_DIR: Path = DATA_DIR / "scenario_a"
    SCENARIO_B_DIR: Path = DATA_DIR / "scenario_b"
    UPLOADS_DIR: Path = BACKEND_DIR / "uploads"
    STORAGE_DIR: Path = BACKEND_DIR / "storage"
    EVIDENCE_STORAGE_DIR: Path = STORAGE_DIR / "evidence"
    DERIVED_STORAGE_DIR: Path = STORAGE_DIR / "derived"
    WHATSAPP_STORAGE_DIR: Path = STORAGE_DIR / "whatsapp"
    REPORTS_STORAGE_DIR: Path = STORAGE_DIR / "reports"
    TEMP_STORAGE_DIR: Path = STORAGE_DIR / "temp"
    REPORTS_DIR: Path = ROOT_DIR / "reports" / "generated"

    API_HOST: str = os.getenv("API_HOST", "127.0.0.1")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    FRONTEND_ORIGIN: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
    DATABASE_URL: str | None = os.getenv("DATABASE_URL") or None
    SQL_ECHO: bool = os.getenv("SQL_ECHO", "false").lower() in {"1", "true", "yes"}

    # Optional Layer 3 Threat Intelligence & Layer 4 Advisory Summary Keys (from gitignored .env only)
    IPINFO_TOKEN: str | None = os.getenv("IPINFO_TOKEN") or None
    ABUSEIPDB_API_KEY: str | None = os.getenv("ABUSEIPDB_API_KEY") or None
    GROQ_API_KEY: str | None = os.getenv("GROQ_API_KEY") or None

    DISPLAY_TIMEZONE: str = "Asia/Kolkata"
    MAX_UPLOAD_BYTES: int = int(os.getenv("MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))
    MAX_PCAP_PACKETS: int = int(os.getenv("MAX_PCAP_PACKETS", "5000"))

    @property
    def effective_database_url(self) -> str:
        """Return configured DATABASE_URL (PostgreSQL) or persistent local SQLite fallback."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return f"sqlite:///{(self.STORAGE_DIR / 'trace_local.db').as_posix()}"

    @property
    def is_postgresql(self) -> bool:
        return self.effective_database_url.startswith("postgresql")

    @property
    def cors_origins(self) -> list[str]:
        origins = {
            self.FRONTEND_ORIGIN,
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        }
        return sorted(origins)


settings = Settings()
settings.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
settings.EVIDENCE_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
settings.DERIVED_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
settings.WHATSAPP_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
settings.REPORTS_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
settings.TEMP_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
settings.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
