"""Starts the tool the way a client does, and does a claim in it.

    python -m tests.starting ../start.bat

Then it's stopped as if the computer went off, and started again: the claim must still be there.
Only for a computer without real claims, as it adds a client.
"""

import os
import signal
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import httpx

from app.export.reversals import FIELDS
from app.local import ADDRESS
from tests.export import utility
from tests.speed import (
    CLIENTS,
    SIDES,
    Person,
    edit,
    make_files,
    month_before_last,
    prepare,
)

MOST_SECONDS_TO_START = 600  # the first start downloads Python and the packages


def start(command: list[str] | str) -> subprocess.Popen:
    began = time.perf_counter()
    settings = {**os.environ, "GST_TOOL_NO_BROWSER": "1"}
    if command[0].endswith(".bat"):  # exactly what Windows does on a double-click
        command = f'cmd.exe /c ""{Path(command[0]).resolve()}" "'
    tool = subprocess.Popen(command, env=settings, stdin=subprocess.DEVNULL, start_new_session=True)
    while time.perf_counter() - began < MOST_SECONDS_TO_START:
        assert tool.poll() is None, "the tool stopped"
        try:
            if "GST refund tool" in httpx.get(ADDRESS, trust_env=False).text:
                print(f"Started in {time.perf_counter() - began:.0f} seconds", flush=True)
                return tool
        except httpx.TransportError:
            time.sleep(0.5)
    raise SystemExit("It didn't start")


def stop_hard(tool: subprocess.Popen) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/f", "/t", "/pid", str(tool.pid)], check=True)
    else:
        os.killpg(tool.pid, signal.SIGKILL)
    tool.wait()


def do_a_claim(person: Person) -> str:
    claim, _ = prepare(person, 0, make_files(CLIENTS[0], month_before_last(), 300))
    edit(person, claim)
    for side in SIDES:
        correct(person, f"{claim}/{side}/rows")
    version = person.ask("GET", claim.rsplit("/", 1)[0])[0]["version"]
    wanted = {"seen": version, "reversals": dict.fromkeys(FIELDS, "0")}
    person.job(claim, "/export/files", json=wanted)
    return claim


def correct(person: Person, path: str) -> None:
    """Types what's missing on every row of a side. Only inward has a category."""

    def rows(**filters) -> list[dict]:
        return person.ask("GET", path, params={"limit": 1000, **filters})["rows"]

    while open_rows := rows(only="Errors"):
        row = open_rows[0]
        for column, typed in (("hsn", "640620"), ("category", "Inputs"), ("rate", "18")):
            [row] = [r for r in rows() if r["id"] == row["id"]]
            if row["status"] == "Ready":
                break
            cell = {"seen": row["version"], "column": column, "typed": typed}
            person.ask("PATCH", f"{path}/{row['id']}", json=cell)


def read_json(person: Person, claim: str) -> bytes:
    [file] = person.ask("GET", f"{claim}/export/files")
    return person.http.get(f"/api{claim}/export/files/{file['id']}").content


def main(command: list[str]) -> None:
    tool = start(command)
    try:
        person = Person(ADDRESS)
        claim = do_a_claim(person)
        made = read_json(person, claim)
        assert utility.errors(utility.read(made), date.today()) == []
        print("A whole claim is done", flush=True)
    finally:
        stop_hard(tool)
    tool = start(command)
    try:
        assert read_json(Person(ADDRESS), claim) == made
        print("It's still there after the tool was stopped suddenly", flush=True)
    finally:
        stop_hard(tool)


if __name__ == "__main__":
    main(sys.argv[1:])
