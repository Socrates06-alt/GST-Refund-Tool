"""How long a very large month takes, with five people working at once.

    python -m tests.speed

It starts the web app and the worker as they really run, and sends them requests. It uses the
empty database in TEST_DATABASE_URL, and deletes everything in it.
"""

import os
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import httpx
from alembic import command
from sqlalchemy import text

from app.core.dates import Month
from app.export.reversals import FIELDS
from app.storage.database import open_database
from tests.conftest import alembic_config
from tests.export import utility
from tests.samples import sales
from tests.samples import workbooks as samples

ROWS, PEOPLE, EDITS = 10_000, 5, 12  # rows on each side, and edits on each
MYSELF = {"email": "someone@example.com", "password": "only for tests"}
SIDES = ("inward", "outward")
MOST_SECONDS_TO_FILL, MOST_SECONDS_TO_EDIT = 60, 1


def month_before_last() -> Month:
    """Always within the time limit, whenever this is run."""
    today = date.today()
    months = today.year * 12 + today.month - 1 - 2
    return Month(months // 12, months % 12 + 1)


def make_files(gstin: str, month: Month, rows: int) -> tuple[bytes, dict[str, bytes]]:
    """The master and the other files, with as many rows on each side.

    Half the invoices have two items. The first 100 aren't in the registers, so need typing.
    """
    suppliers = [(f"Supplier {n}", samples.make_gstin("32", "K", n + 1)) for n in range(400)]
    on = f"05/{month.month:02d}/{month.year}"
    invoices, items, made, number = [], [], 0, 0
    while made < rows:
        supplier, value = suppliers[number % 400], 1000 + number
        two = number % 3 == 0 and number >= 100 and made + 2 <= rows
        tax = round(value * 0.09, 2)
        invoice = samples.Invoice(supplier, f"S/{number}", on, value, cgst=tax, sgst=tax)
        invoices.append(invoice)
        if number >= 100:
            parts = [(value - 400, "640620"), (400, "640610")] if two else [(value, "640620")]
            items += [samples.Item(supplier, f"S/{number}", on, "SOLE", h, v, 18) for v, h in parts]
        made += 2 if two else 1
        number += 1
    year = month.year if month.month >= 4 else month.year - 1
    period = (str(month).split()[0], f"{year}-{(year + 1) % 100:02d}")
    master = [(s, h, "Inputs") for s in suppliers for h in ("640620", "640610")]
    sold = make_sales(month, rows)
    return samples.to_bytes(samples.master(master)), {
        "2B.xlsx": samples.to_bytes(samples.gstr_2b(invoices, gstin=gstin, period=period)),
        "purchases.xlsx": samples.to_bytes(samples.register(items)),
        "GSTR-1.json": sales.to_json(sales.gstr_1(sold, gstin=gstin, month=month.as_claim)),
        "sales.xlsx": samples.to_bytes(sales.sales_register(sold[100:])),
    }


def make_sales(month: Month, rows: int) -> list[sales.Sale]:
    buyers = [(f"Buyer {n}", samples.make_gstin("32", "L", n + 1)) for n in range(400)]
    on = f"06-{month.as_period}"
    made, sold = 0, []
    while made < rows:
        number = len(sold)
        lines = (sales.SANDAL_A, sales.GLUE)[: 1 + (number % 3 == 0 and number >= 100)]
        sold.append(sales.Sale(buyers[number % 400], f"B/{number}", on, lines))
        made += len(lines)
    return sold


class Person:
    def __init__(self, address: str) -> None:
        self.http = httpx.Client(base_url=address, timeout=120, trust_env=False)
        self.waits: list[float] = []
        new = self.http.get("/api/sign-in").json()["is_new"]
        self.ask("POST", "/sign-in/first" if new else "/sign-in", json=MYSELF)

    def ask(self, method: str, path: str, **sent):
        started = time.perf_counter()
        answer = self.http.request(method, f"/api{path}", **sent)
        self.waits.append(time.perf_counter() - started)
        answer.raise_for_status()
        return answer.json() if answer.content else None

    def job(self, claim: str, path: str, **sent) -> float:
        started = time.perf_counter()
        job = self.ask("POST", claim + path, **sent)
        while job["status"] in ("Waiting", "Working"):
            time.sleep(0.1)
            job = self.ask("GET", f"{claim}/jobs/{job['id']}")
        assert job["status"] == "Done", job
        return time.perf_counter() - started


def prepare(person: Person, place: int, files: tuple[bytes, dict[str, bytes]]):
    """A client with a filled claim. Gives its path and the seconds each part took."""
    master, uploads = files
    new = {"name": f"Client {place}", "gstin": CLIENTS[place]}
    client = f"/clients/{person.ask('POST', '/clients', json=new)['id']}"
    person.ask("POST", f"{client}/master/file", files={"file": ("m.xlsx", master)})
    claim = f"{client}/claims/{person.ask('POST', f'{client}/claims')['id']}"
    took = {}
    for name, content in uploads.items():
        took[f"read {name}"] = person.job(claim, "/files", files={"file": (name, content)})
    person.ask("PUT", f"{claim}/ticks", json={"final_2b": True, "registers_are_for_client": True})
    took["fill"] = person.job(claim, "/fill")
    return claim, took


def edit(person: Person, claim: str) -> list[float]:
    """Types an HSN on row after row. Each takes as long as the client waits for the answer."""
    waits = []
    for side in SIDES:
        path = f"{claim}/{side}/rows"
        page = person.ask("GET", path, params={"only": "Errors", "limit": EDITS})
        person.waits.clear()
        for row in page["rows"]:
            cell = {"seen": row["version"], "column": "hsn", "typed": "640620"}
            person.ask("PATCH", f"{path}/{row['id']}", json=cell)
        waits += person.waits
    return waits


def export(person: Person, claim: str) -> dict[str, float]:
    for side in SIDES:
        path = f"{claim}/{side}/rows"
        while rows := person.ask("GET", path, params={"only": "Errors"})["rows"]:
            for row in rows:
                cell = {"seen": row["version"], "column": "hsn", "typed": "640620"}
                person.ask("PATCH", f"{path}/{row['id']}", json=cell)
    started = time.perf_counter()
    summary = person.ask("GET", f"{claim}/export/summary")
    took = {"summary": time.perf_counter() - started}
    assert summary["inward"]["in_1a"] == summary["inward"]["in_2b"]
    assert summary["outward"]["in_1a"] == summary["outward"]["in_gstr1"]
    [mine] = person.ask("GET", claim.rsplit("/", 1)[0])
    wanted = {"seen": mine["version"], "reversals": dict.fromkeys(FIELDS, "0")}
    took["JSON"] = person.job(claim, "/export/files", json=wanted)
    files = person.ask("GET", f"{claim}/export/files")
    print("files:", [(file["name"], file["rows"]) for file in files])
    for file in files:
        content = person.http.get(f"/api{claim}/export/files/{file['id']}").content
        assert utility.errors(utility.read(content), date.today()) == []
    return took


CLIENTS = [samples.make_gstin("32", "S", 100 + n) for n in range(PEOPLE + 1)]


def main(url: str) -> bool:
    engine = open_database(url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(alembic_config(url), "head")
    engine.dispose()

    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    month = month_before_last()
    sizes = [ROWS, *[1200] * (PEOPLE - 1), ROWS]
    files = [make_files(g, month, rows) for g, rows in zip(CLIENTS, sizes, strict=True)]
    with tempfile.TemporaryDirectory() as folder:
        settings = os.environ | {"DATABASE_URL": url, "FILES_FOLDER": folder}
        web = ["uvicorn", "--factory", "app.web.app:from_settings", "--port", str(port)]
        running = [
            subprocess.Popen([sys.executable, "-m", *what], env=settings)
            for what in ([*web, "--log-level", "warning"], ["app.web.worker"], ["app.web.worker"])
        ]
        try:
            return measure(f"http://127.0.0.1:{port}", files)
        finally:
            for one in running:
                one.terminate()
                one.wait()


def measure(address: str, files: list[tuple[bytes, dict[str, bytes]]]) -> bool:
    people = [Person(address) for _ in range(PEOPLE + 1)]
    for _ in range(100):
        try:
            people[0].ask("GET", "/clients")
            break
        except httpx.TransportError:
            time.sleep(0.1)
    with ThreadPoolExecutor(PEOPLE + 1) as at_once:
        claim, took = prepare(people[0], 0, files[0])
        others = list(at_once.map(
            lambda n: prepare(people[n], n, files[n])[0], range(1, PEOPLE)
        ))  # fmt: skip
        claims = [claim, *others]
        # Five people edit, while a sixth uploads and fills another 10,000 rows
        busy = at_once.submit(prepare, people[PEOPLE], PEOPLE, files[PEOPLE])
        waits = [w for each in at_once.map(edit, people[:PEOPLE], claims) for w in each]
        assert not busy.done()
        busy.result()
        took |= export(people[0], claim)
    for name, seconds in took.items():
        print(f"{name}: {seconds:.1f} s")
    print(f"an edit, {len(waits)} in all: usually {sorted(waits)[len(waits) // 2]:.2f} s,",
          f"longest {max(waits):.2f} s")  # fmt: skip
    return took["fill"] < MOST_SECONDS_TO_FILL and max(waits) < MOST_SECONDS_TO_EDIT


if __name__ == "__main__":
    fast_enough = main(os.environ["TEST_DATABASE_URL"])
    print("Fast enough" if fast_enough else "Too slow")
    sys.exit(not fast_enough)
