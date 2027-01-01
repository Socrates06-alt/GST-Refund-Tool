"""Settings, taken from the machine it runs on. Passwords are never written in the code."""

import os
from pathlib import Path

SCREENS_FOLDER = Path(__file__).parents[2] / "frontend"


def database_url() -> str:
    """Such as postgresql+psycopg://user:password@host/name"""
    return os.environ["DATABASE_URL"]


def files_folder() -> Path:
    """Where uploaded files are kept. It must not be a folder the web can open."""
    return Path(os.environ["FILES_FOLDER"])


def backups_folder() -> Path | None:
    """Where the daily backups go, if they're made. The web app only says when the last one was."""
    folder = os.environ.get("BACKUPS_FOLDER")
    return Path(folder) if folder else None


def account() -> tuple[str, str] | None:
    """An email and a password to make an account with, where no command can be run online."""
    email, password = os.environ.get("ACCOUNT_EMAIL"), os.environ.get("ACCOUNT_PASSWORD")
    return (email, password) if email and password else None
