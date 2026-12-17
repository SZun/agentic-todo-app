"""Settings defaults and env overrides for the consolidated app."""

import importlib
import uuid

import pytest


def _reload_settings():
    from app import settings

    return importlib.reload(settings)


_ALL_KEYS = (
    "DATABASE_URL",
    "AUTH_ENABLED",
    "ALLOWED_GITHUB_USER",
    "GITHUB_CLIENT_ID",
    "GITHUB_CLIENT_SECRET",
    "AUTH_STATE_SECRET",
    "ALLOWED_ORIGIN",
    "FRONTEND_URL",
    "DEV_USER_ID",
)


def test_defaults_without_env(monkeypatch):
    for key in _ALL_KEYS:
        monkeypatch.delenv(key, raising=False)
    settings = _reload_settings()
    assert (
        settings.DATABASE_URL
        == "postgresql+asyncpg://postgres:postgres@localhost:5432/todo_app_dev"
    )
    assert settings.AUTH_ENABLED is False
    assert settings.ALLOWED_ORIGIN == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://szun.github.io",
    ]
    assert settings.FRONTEND_URL == "http://localhost:5173/test-app/"
    assert isinstance(settings.DEV_USER_ID, uuid.UUID)
    # Dev fallback: a fresh random secret per process when unset.
    assert settings.AUTH_STATE_SECRET


def test_env_overrides(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+asyncpg://x:y@localhost:5432/custom"
    )
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("ALLOWED_GITHUB_USER", "szun")
    monkeypatch.setenv("ALLOWED_ORIGIN", "https://example.com")
    monkeypatch.setenv("FRONTEND_URL", "https://example.com/")
    settings = _reload_settings()
    assert settings.DATABASE_URL == "postgresql+asyncpg://x:y@localhost:5432/custom"
    assert settings.AUTH_ENABLED is True
    assert settings.ALLOWED_GITHUB_USER == "szun"
    assert settings.ALLOWED_ORIGIN == ["https://example.com"]
    assert settings.FRONTEND_URL == "https://example.com/"


def test_auth_state_secret_stable_when_set(monkeypatch):
    monkeypatch.setenv("AUTH_STATE_SECRET", "fixed-secret")
    settings = _reload_settings()
    assert settings.AUTH_STATE_SECRET == "fixed-secret"


def test_database_url_requires_asyncpg_scheme(monkeypatch):
    """A bare postgresql:// URL resolves to psycopg (not installed) and crashes
    at import with a cryptic ModuleNotFoundError — fail fast with a clear one."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://x:y@localhost:5432/db")
    with pytest.raises(ValueError, match="asyncpg"):
        _reload_settings()


def test_libpq_query_params_normalized_for_asyncpg(monkeypatch):
    """Neon console URLs carry libpq-only params (channel_binding, sslmode);
    asyncpg rejects them as kwargs and every connection fails. Normalize:
    drop channel_binding (negotiated automatically over TLS), sslmode -> ssl."""
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+asyncpg://x:y@ep-pooler.example.com/db"
        "?channel_binding=require&sslmode=require",
    )
    settings = _reload_settings()
    assert "channel_binding" not in settings.DATABASE_URL
    assert "sslmode" not in settings.DATABASE_URL
    assert "ssl=require" in settings.DATABASE_URL