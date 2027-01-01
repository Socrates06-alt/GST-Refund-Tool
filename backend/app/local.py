"""Runs the whole tool on one computer, for one person: start.bat starts this.

It has its own database, so nothing else needs to be installed. Everything is saved in one
folder on that computer, with a backup each day, and no other computer can open the tool.

    python -m app.local                  starts it
    python -m app.local new-password     forgets the password first, and keeps the saved work
    python -m app.local restore-backup   asks which backup to bring back first
"""

import contextlib
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from collections.abc import Awaitable, Callable
from pathlib import Path
from urllib.request import urlopen

import pixeltable_pgserver
import uvicorn
from alembic import command
from alembic.config import Config
from fastapi import FastAPI, Request
from sqlalchemy import Engine
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import PlainTextResponse, Response

from app import config
from app.setup.accounts import remove_accounts
from app.storage import backup
from app.storage.database import action, open_database
from app.web.app import from_settings

HOST, PORT = "127.0.0.1", 8610
ADDRESS = f"http://{HOST}:{PORT}"
BACKEND = Path(__file__).parents[1]
DATABASE_PROGRAMS = Path(pixeltable_pgserver.__file__).parent / "pginstall" / "bin"


def saved_in() -> Path:
    """The folder with the database and the uploaded files."""
    if chosen := os.environ.get("GST_TOOL_FOLDER"):
        return Path(chosen)
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "GST-Refund-Tool"


def only_this_computer(app: FastAPI) -> None:
    """Another website open in the browser mustn't reach the tool."""
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[HOST, "localhost"])

    @app.middleware("http")
    async def refuse_other_sites(
        request: Request, answer: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        opened_directly = request.method == "GET" and not request.url.path.startswith("/api")
        site = request.headers.get("sec-fetch-site", "none")
        if site not in ("same-origin", "none") and not opened_directly:
            return PlainTextResponse("Not allowed", 403)
        return await answer(request)


def is_running() -> bool:
    try:
        with urlopen(ADDRESS, timeout=2) as page:
            return b"GST refund tool" in page.read()
    except OSError:
        return False


def port_is_taken() -> bool:
    with socket.socket() as found:
        return found.connect_ex((HOST, PORT)) == 0


def open_once_ready() -> None:
    while not is_running():
        time.sleep(0.2)
    print(f"\nThe tool is open in your browser: {ADDRESS}")
    print("Keep this window open while you work. Close it to stop the tool.\n", flush=True)
    if not os.environ.get("GST_TOOL_NO_BROWSER"):
        webbrowser.open(ADDRESS)


def forget_password(engine: Engine) -> None:
    with action(engine) as session:
        remove_accounts(session)
    print("The password is removed. Choose a new one in the browser.")


def restore_backup(_: Engine) -> None:
    backup.choose(config.database_url(), config.files_folder(), config.backups_folder())


FIRST = {"new-password": forget_password, "restore-backup": restore_backup}


def main(wanted: str = "") -> None:
    if wanted and wanted not in FIRST:
        sys.exit(f"Use {' or '.join(FIRST)}")
    if is_running():
        if wanted:
            sys.exit("Close the tool's window first, then start this again.")
        print("The tool is already running.")
        webbrowser.open(ADDRESS)
        return
    if port_is_taken():
        sys.exit(f"Another program is using {ADDRESS}. Close it, then start again.")

    folder = saved_in()
    folder.mkdir(parents=True, exist_ok=True)
    database = pixeltable_pgserver.get_server(folder / "database")
    os.environ["DATABASE_URL"] = database.get_uri(driver="psycopg")
    os.environ["FILES_FOLDER"] = str(folder / "files")
    os.environ["BACKUPS_FOLDER"] = str(folder / "backups")
    os.environ["PATH"] = f"{DATABASE_PROGRAMS}{os.pathsep}{os.environ['PATH']}"
    (folder / "files").mkdir(exist_ok=True)
    tables = Config(toml_file=BACKEND / "pyproject.toml")
    command.upgrade(tables, "head")
    if wanted:
        engine = open_database(config.database_url())
        FIRST[wanted](engine)
        engine.dispose()
        command.upgrade(tables, "head")  # the backup may be from an older version

    app = from_settings(adds_first_account=True)
    only_this_computer(app)
    beside = [["app.web.worker"], ["app.storage.backup", "daily", str(folder / "backups")]]
    helpers = [subprocess.Popen([sys.executable, "-m", *one], cwd=BACKEND) for one in beside]
    threading.Thread(target=open_once_ready, daemon=True).start()
    try:
        with contextlib.suppress(KeyboardInterrupt):
            uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
    finally:
        for helper in helpers:
            helper.terminate()
            helper.wait()
        database.cleanup()


if __name__ == "__main__":
    main(*sys.argv[1:])
