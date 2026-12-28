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
