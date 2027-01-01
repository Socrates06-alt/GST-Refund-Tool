"""Saves everything to a folder, and brings it back.

    python -m app.storage.backup save /backups
    python -m app.storage.backup daily /backups
    python -m app.storage.backup restore /backups/2025-03-31-020000
    python -m app.storage.backup choose /backups

"daily" keeps running, and keeps the last 14. "restore" needs an empty database, so it can never
overwrite one in use. "choose" lists the backups, and puts the one picked in place of what's there.
The web app and the worker must be stopped first.
"""

import contextlib
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, make_url, text

from app import config

DATABASE_FILE, FILES = "database.dump", "files"
NAME, UNFINISHED = "%Y-%m-%d-%H%M%S", ".unfinished"
KEEP, EVERY = 14, timedelta(days=1)
LOOK_AGAIN = 600  # seconds. The computer may have been off when a backup was due


def save(url: str, files: Path, backups: Path) -> Path:
    target = backups / datetime.now().strftime(NAME)
    # It gets its proper name only when complete, so a broken backup is never taken for a good one
    unfinished = target.with_name(target.name + UNFINISHED)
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


def list_backups(backups: Path) -> list[Path]:
    """The complete ones, the oldest first. Nothing else in the folder is ever touched."""
    found = backups.iterdir() if backups.exists() else ()
    return sorted(one for one in found if re.fullmatch(r"\d{4}(-\d\d){2}-\d{6}", one.name))


def made_at(backup: Path) -> datetime:
    return datetime.strptime(backup.name, NAME).astimezone()


def last_backup(backups: Path) -> datetime | None:
    found = list_backups(backups)
    return made_at(found[-1]) if found else None


def save_if_due(url: str, files: Path, backups: Path) -> Path | None:
    """The older ones go only once the new one is complete."""
    last = last_backup(backups)
    if last and datetime.now().astimezone() - last < EVERY:
        return None
    for broken in backups.glob(f"*{UNFINISHED}"):
        shutil.rmtree(broken)
    made = save(url, files, backups)
    for old in list_backups(backups)[:-KEEP]:
        shutil.rmtree(old)
    return made


def save_daily(url: str, files: Path, backups: Path) -> None:
    while True:
        try:
            save_if_due(url, files, backups)
        except Exception:  # such as a full disk. It's tried again, and the last ones stay
            logging.getLogger("gst").exception("the backup couldn't be made")
        time.sleep(LOOK_AGAIN)


def replace(url: str, files: Path, backups: Path, chosen: Path) -> None:
    """What's there now is backed up first, so this can be taken back too."""
    save(url, files, backups)
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    engine.dispose()
    for file in files.iterdir():
        file.unlink()
    restore(url, files, chosen)


def choose(url: str, files: Path, backups: Path) -> None:
    found = list_backups(backups)[::-1]
    if not found:
        sys.exit("There's no backup yet.")
    for number, one in enumerate(found, 1):
        print(f"{number:>4}  {made_at(one):%d-%m-%Y %H:%M}")
    typed = input("\nType the number of the backup to bring back, or only Enter to stop: ").strip()
    if typed not in map(str, range(1, len(found) + 1)):
        sys.exit("Nothing was changed.")
    replace(url, files, backups, found[int(typed) - 1])
    print("The backup is back. What was there before is now the newest backup.")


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
    logging.basicConfig()
    what, folder = sys.argv[1], Path(sys.argv[2])
    do = {"save": save, "daily": save_daily, "restore": restore, "choose": choose}[what]
    with contextlib.suppress(KeyboardInterrupt):
        do(config.database_url(), config.files_folder(), folder)
