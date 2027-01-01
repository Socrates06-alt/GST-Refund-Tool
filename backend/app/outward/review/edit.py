"""What follows when the client changes something in one outward document.

Everything here works on the sheet in memory. Nothing is read or saved.
"""

from collections.abc import Mapping
from dataclasses import asdict, replace

from app.core.amounts import Amounts
from app.core.money import add_up, to_paisa
from app.core.source import Source
from app.outward.from_gstr1 import DETAIL_SOURCES, Part
from app.outward.hsn import Hsns
from app.outward.review.check_invoice import alike_key
from app.outward.review.columns import AMOUNTS, COLUMNS, DETAILS, TAXES, read_cell
from app.outward.review.sheet import SheetInvoice, SheetRow
from app.outward.rows import make_rows
from app.outward.totals import part_at, taxes_at
from app.review.cells import put, with_value


def change_cell(invoice: SheetInvoice, row: SheetRow, name: str, typed: object) -> bool:
    """Puts in what was typed, and works out what follows. False if nothing changed."""
    target = invoice if name in DETAILS else row
    value, unreadable = read_cell(name, typed)
    if value == getattr(target, name) and unreadable == target.unreadable.get(name, ""):
        return False
    put(target, name, value, Source.TYPED, unreadable)
    if name in ("value", "rate"):
        work_out_taxes(invoice, row)
    if name not in DETAILS:
        join_alike(invoice)
    return True


def work_out_taxes(invoice: SheetInvoice, row: SheetRow) -> None:
    """Value × rate, under the heads GSTR-1 has. A B2C-Small row can have its own."""
    if row.value is None or row.rate is None:
        return
    part, own = part_at(invoice.parts, row.rate), Amounts.of(row)
    like = own if invoice.is_small and own.tax else part.amounts if part else invoice.gstr1
    amounts = taxes_at(row.value, row.rate, like)
    for name in ("igst", "cgst", "sgst"):
        amount = to_paisa(getattr(amounts, name)) or None
        put(row, name, amount, Source.CALCULATED if amount else None)


def join_alike(invoice: SheetInvoice) -> None:
    """Rows with the same HSN and rate become one, and their amounts are added."""
    if any(row.unreadable for row in invoice.rows):
        return
    kept: list[SheetRow] = []
    joined = []
    for row in invoice.rows:
        key = None if row.left_out else alike_key(row)
        twin = next((k for k in kept if key and not k.left_out and alike_key(k) == key), None)
        if twin is None:
            kept.append(row)
        else:
            _join(twin, row)
            joined.append(twin)
    invoice.rows = kept
    for row in joined:
        _fill_cess(invoice, row)


def _join(row: SheetRow, other: SheetRow) -> None:
    for name in AMOUNTS:
        given = [a for a in (getattr(row, name), getattr(other, name)) if a is not None]
        typed = row.is_typed(name) or other.is_typed(name)
        source = Source.TYPED if typed else row.sources.get(name) or other.sources.get(name)
        put(row, name, add_up(*given) if given else None, source if given else None)
    if other.is_typed("hsn"):  # so it stays when the claim is filled again
        put(row, "hsn", row.hsn, Source.TYPED)
    row.items = list(dict.fromkeys([*row.items, *other.items]))
    row.groups = list(dict.fromkeys([*row.groups, *other.groups]))
    row.added = row.added and other.added


def _fill_cess(invoice: SheetInvoice, row: SheetRow) -> None:
    """While the rate had several rows, the tool couldn't tell which has the cess."""
    part = part_at(invoice.parts, row.rate)
    only = sum(each.rate == row.rate for each in invoice.rows) == 1
    if part and part.cess and only and row.cess is None and not row.is_typed("cess"):
        put(row, "cess", part.cess, Source.GSTR_1)


def add_row(invoice: SheetInvoice, typed: Mapping[str, object]) -> SheetRow:
    """A row at the end with what the client typed. It isn't joined with another one yet."""
    row = SheetRow(added=True)
    for name in COLUMNS:
        if name not in DETAILS and typed.get(name):
            value, unreadable = read_cell(name, typed[name])
            put(row, name, value, Source.TYPED, unreadable)
    if not any(typed.get(name) for name in TAXES):
        work_out_taxes(invoice, row)
    invoice.rows = [*invoice.rows, row]
    return row


def use_gstr1_amounts(invoice: SheetInvoice, row: SheetRow) -> None:
    """Only if each rate has one row. In B2C-Small it's for the row picked, as the others are right.

    They count as typed, so they stay when the claim is filled again.
    """
    for each in [row] if invoice.is_small else invoice.rows:
        part: Part = part_at(invoice.parts, each.rate)
        for name, amount in (asdict(part.amounts) | {"cess": part.cess}).items():
            amount = amount if amount or name == "value" else None
            put(each, name, amount, Source.TYPED if amount is not None else None)


def put_back_details(invoice: SheetInvoice) -> None:
    for name, value in asdict(invoice.original).items():
        put(invoice, name, value, DETAIL_SOURCES.get(name))


def remove_match(invoice: SheetInvoice) -> None:
    """It then counts as not in the register: a row for each rate, with its HSN missing."""
    invoice.match_removed = True
    invoice.match = invoice.totals = invoice.register_value = invoice.register_tax = None
    invoice.register_number = invoice.register_gstin = ""
    invoice.old_rates = []
    filled = [SheetRow(**_plain(asdict(row))) for row in make_rows(invoice.document, None, Hsns())]
    old = [row.id for row in invoice.rows]
    ids = [*old, *[None] * len(filled)]
    invoice.rows = [replace(row, id=row_id) for row, row_id in zip(filled, ids, strict=False)]


def _plain(values: dict) -> dict:
    return {name: list(v) if isinstance(v, tuple) else v for name, v in values.items()}


def fill_hsn(row: SheetRow, hsn: str, source: Source) -> None:
    put(row, "hsn", hsn, source)
    row.hsn_options = []
    row.unreadable = with_value(row.unreadable, "hsn", None)
