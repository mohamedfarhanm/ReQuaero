import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return f"sqlite:///{BASE_DIR / 'instance' / 'requaero.db'}"
    # Render/Heroku sometimes give postgres://, SQLAlchemy needs postgresql://
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UNPAYWALL_EMAIL = os.environ.get("UNPAYWALL_EMAIL", "requaero@example.com")
    HTTP_TIMEOUT = 10  # seconds, for Crossref / Unpaywall calls
    MAX_PDF_BYTES = 25 * 1024 * 1024


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"  # in-memory, never touches real data
    SECRET_KEY = "test"
