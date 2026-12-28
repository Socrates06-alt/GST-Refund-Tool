"""Saves everything to a folder, and brings it back.

    python -m app.storage.backup save /backups
    python -m app.storage.backup restore /backups/2025-03-31-020000

Restoring needs an empty database, so it can never overwrite one in use. The daily run is set up
where the tool is hosted.
"""

import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import make_url

from app import config

DATABASE_FILE, FILES = "database.dump", "files"


def save(url: str, files: Path, backups: Path) -> Path:
    target = backups / datetime.now().strftime("%Y-%m-%d-%H%M%S")
    # It gets its proper name only when complete, so a broken backup is never taken for a good one
    unfinished = target.with_name(target.name + ".unfinished")
    unfinished.mkdir(parents=True, mode=0o700)
    dump = str(unfinished / DATABASE_FILE)
    _run(url, "pg_dump", "--format=custom", "--no-owner", f"--file={dump}")
    shutil.copytree(files, unfinished / FILES)
    return unfinished.rename(target)


def restore(url: str, files: Path, backup: Path) -> None:
    if files.exists() and any(files.iterdir()):
        raise FileExistsError(f"{files} isn't empty")
    options = ["--no-owner", "--exit-on-error", "--single-transaction"]
    _run(
        url,
        "pg_restore",
        *options,
        f"--dbname={make_url(url).database}",
        str(backup / DATABASE_FILE),
    )
    shutil.copytree(backup / FILES, files, dirs_exist_ok=True)


def _run(url: str, program: str, *options: str) -> None:
    """The password goes through the environment, so it isn't seen in the list of programs."""
    to = make_url(url)
    settings = {
        "PGHOST": to.host or to.query.get("host"),
        "PGPORT": to.port and str(to.port),
        "PGUSER": to.username,
        "PGPASSWORD": to.password,
        "PGDATABASE": to.database,
    }
    environment = os.environ | {name: value for name, value in settings.items() if value}
    subprocess.run([program, *options], env=environment, check=True)


if __name__ == "__main__":
    what, folder = sys.argv[1], Path(sys.argv[2])
    {"save": save, "restore": restore}[what](config.database_url(), config.files_folder(), folder)
