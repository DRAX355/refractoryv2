"""
app/core/config.py
==================
Global application settings loaded from environment variables / .env file.
Uses pydantic-settings for validation and type coercion.
"""
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"
    app_title: str = "RefractoryAI — Drawing Intelligence API"
    app_version: str = "1.0.0"
    app_build: str = "2026.12.01"

    # ── External Tool Paths ───────────────────────────────────
    # Tesseract OCR binary path
    tesseract_cmd: str = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    # Poppler bin path for pdf2image (empty = auto-detect on Linux)
    poppler_path: str = ""

    # ── Model Config ─────────────────────────────────────────
    grounding_dino_model: str = "IDEA-Research/grounding-dino-base"
    device: str = "cpu"  # "cpu" | "cuda"

    # ── Data Directories ─────────────────────────────────────
    sample_drawings_dir: Path = Path("data/sample_drawings")
    outputs_dir: Path = Path("data/outputs")

    # ── Upload Limits ─────────────────────────────────────────
    max_upload_size_mb: int = 50

    @field_validator("tesseract_cmd", mode="after")
    @classmethod
    def resolve_tesseract_cmd(cls, v: str) -> str:
        import os, shutil
        if v and os.path.exists(v):
            return v
        found = shutil.which("tesseract")
        if found:
            return found
        if os.name != "nt" and os.path.exists("/usr/bin/tesseract"):
            return "/usr/bin/tesseract"
        return v

    @field_validator("poppler_path", mode="after")
    @classmethod
    def resolve_poppler_path(cls, v: str) -> str:
        import os
        if v and os.path.exists(v):
            return v
        return ""

    @field_validator("outputs_dir", "sample_drawings_dir", mode="before")
    @classmethod
    def ensure_directories_exist(cls, v: str | Path) -> Path:
        p = Path(v)
        if not p.is_absolute():
            project_root = Path(__file__).resolve().parent.parent.parent
            p = project_root / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


# Singleton — import this everywhere
settings = Settings()
