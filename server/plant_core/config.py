import os
from pathlib import Path

from sqlalchemy import URL


def secret(name: str) -> str:
    if value := os.getenv(name):
        return value
    return (Path(os.getenv("SECRETS_DIR", "/run/plant")) / name.lower()).read_text().strip()


def database_url():
    return os.getenv("DATABASE_URL") or URL.create(
        "postgresql+psycopg",
        username="plant",
        password=secret("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST", "postgres"),
        database="plant",
    )


def secure_cookie() -> bool:
    return os.getenv("COOKIE_SECURE", "false").lower() == "true"
