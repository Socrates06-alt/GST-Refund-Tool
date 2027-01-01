"""What the client reads of the outward side before the JSON is made."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.dates import financial_year
from app.core.file_kind import FileKind
from app.core.money import add_up, write_rate
from app.core.source import Source
from app.export.summary import (
    About,
    ChangedRate,
    ChangedValue,
    CloseMatch,
    CountedAsBlank,
    LeftOut,
    OnlyInRegister,
    Part,
    Repeat,
    Totals,
    blank_cells,
    parts,
    register_entry,
    sign,
    total_of,
    totals_of,
    write_rates,
)
from app.outward.b2c_small import small_parts
from app.outward.fill import find_unused
from app.outward.from_gstr1 import Part as AtRate
from app.outward.from_gstr1 import Sale, SupplyType
from app.outward.matching import MatchKind
from app.outward.review.columns import COLUMNS, DETAILS, TAXES
from app.outward.review.sheet import SheetInvoice, SheetRow
from app.outward.review.store import TABLES
from app.outward.totals import Totals as Compared
from app.outward.totals import part_at
from app.readers.register_lines import dates_outside, how_many_times
from app.review.cells import write_cell
from app.review.store import load_sheet
from app.setup.upload import list_files
from app.setup.uploaded_rows import list_register_items, list_sales, list_small
from app.storage.tables import Claim, ClaimFile


@dataclass(frozen=True)
class OtherGstin:
    about: About
    register_gstin: str


@dataclass(frozen=True)
class GivenHsn:
    """Typed, picked or confirmed by the client. An item is listed once."""

    item: str
    about: About | None  # the document, if it has no item
    hsn: str
    rows: int


@dataclass(frozen=True)
class OtherTable:
    """A table of GSTR-1 that isn't used, such as exports."""

    month: str
    name: str
    documents: int
    value: Decimal


@dataclass(frozen=True)
class WithoutTax:
    """A document that GSTR-1 has only at 0%, so it isn't in 1A."""

    about: About
    value: Decimal


@dataclass(frozen=True)
class OutwardSummary:
    invoices: int
    rows: int
    added: Part  # invoices and debit notes
    credit_notes: Part  # subtracted
    # In GSTR-1, less left out, with what the client changed, is what's in 1A
    in_gstr1: Totals
    left_out_total: Totals
    changed_total: Totals
    in_1a: Totals

    left_out: list[LeftOut]
    rates_changed: list[ChangedRate]
    close_matches: list[CloseMatch]
    repeats_removed: list[Repeat]
    other_gstins: list[OtherGstin]
    hsns_given: list[GivenHsn]
    values_changed: list[ChangedValue]
    only_in_register: list[OnlyInRegister]
    has_register: bool
    dates_not_covered: list[date]
    without_tax: list[WithoutTax]
    other_tables: list[OtherTable]
    counted_as_blank: list[CountedAsBlank]


def summarise(session: Session, claim: Claim) -> OutwardSummary:
    """For a claim without errors."""
    sheet = list(load_sheet(session, TABLES, claim).values())
    files = list_files(session, claim)
    sales = [Sale.of(*pair) for pair in list_sales(session, claim)]
    items = list_register_items(session, claim, FileKind.SALES)
    small = small_parts(list_small(session, claim))
    used = [invoice for invoice in sheet if invoice.used_rows]
    matched = [invoice for invoice in used if invoice.match]

    in_gstr1 = total_of(_signed(i.document_type, *i.parts) for i in _as_filed(sheet))
    left_out = total_of(each for invoice in sheet for each in _left_out_totals(invoice))
    in_1a = total_of(Totals().plus(totals_of(i.used_rows), sign(i.document_type)) for i in used)
    changed = in_1a.plus(in_gstr1, -1).plus(left_out)
    values_changed = [
        change
        for invoice in sheet
        if not invoice.left_out
        for change in (_small_changes(invoice) if invoice.is_small else _changes(invoice))
    ]
    if changed != Totals() and not values_changed:
        raise RuntimeError("1A differs from GSTR-1, and nothing explains it")

    registers = [
        [item for item in items if item.file_id == file.id]
        for file in files
        if file.kind is FileKind.SALES
    ]
    added, credit_notes = parts((i.document_type, i.used_rows) for i in used)
    entries = {
        (i.register_number, financial_year(i.document.document.date)) for i in sheet if i.match
    }
    unused = find_unused(items, entries, small, [month.month for month in claim.months])
    return OutwardSummary(
        invoices=len(used),
        rows=sum(len(invoice.used_rows) for invoice in used),
        added=added,
        credit_notes=credit_notes,
        in_gstr1=in_gstr1,
        left_out_total=left_out,
        changed_total=changed,
        in_1a=in_1a,
        left_out=[one for invoice in sheet for one in _left_out(invoice)],
        rates_changed=[_changed_rate(invoice) for invoice in matched if invoice.old_rates],
        close_matches=[
            CloseMatch(_about(invoice), invoice.register_number)
            for invoice in matched
            if invoice.match == MatchKind.CLOSE
        ],
        repeats_removed=[
            Repeat(_about(i), how_many_times(i.register_value, i.document.whole.value))
            for i in matched
            if i.totals == Compared.REPEAT_REMOVED
        ],
        other_gstins=[
            OtherGstin(_about(invoice), invoice.register_gstin)
            for invoice in matched
            if invoice.register_gstin != invoice.gstin
        ],
        hsns_given=_hsns_given(used),
        values_changed=values_changed,
        only_in_register=[register_entry(entry) for entry in unused],
        has_register=bool(registers),
        dates_not_covered=dates_outside(
            (sale.document.date for sale in sales if not sale.is_note), registers
        )
        if registers
        else [],
        without_tax=[
            WithoutTax(_about_sale(sale), sale.without_tax)
            for sale in sales
            if sale.without_tax and not sale.parts
        ],
        other_tables=_other_tables(files),
        counted_as_blank=blank_cells(files, FileKind.GSTR_1, FileKind.SALES),
    )


def _about(invoice: SheetInvoice) -> About:
    if invoice.is_small:
        return About("", "", str(SupplyType.B2C_SMALL), "", None)
    return About(invoice.name, invoice.gstin, invoice.document_type, invoice.number, invoice.date)


def _about_sale(sale: Sale) -> About:
    one = sale.document
    return About("", one.gstin, one.type or "", one.number, one.date)


# --- Totals -------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Filed:
    document_type: str
    parts: Sequence[AtRate]


def _as_filed(sheet: Sequence[SheetInvoice]) -> list[_Filed]:
    """With the type GSTR-1 has, unless it's unclear there."""
    return [_Filed(i.original.document_type or i.document_type, i.parts) for i in sheet]


def _signed(document_type: str, *at_rates: AtRate) -> Totals:
    amounts = [part.amounts for part in at_rates]
    cess = add_up(*(part.cess for part in at_rates))
    value, *taxes = (
        add_up(*(getattr(one, name) for one in amounts))
        for name in ("value", "igst", "cgst", "sgst")
    )
    totals = Totals(value, *taxes, cess, add_up(*taxes, cess))
    return Totals().plus(totals, sign(document_type))


def _left_out_totals(invoice: SheetInvoice) -> list[Totals]:
    """A whole document as GSTR-1 has it, or a row of B2C-Small as it is here."""
    if invoice.left_out:
        [filed] = _as_filed([invoice])
        return [_signed(filed.document_type, *filed.parts)]
    return [totals_of([row]) for row in invoice.rows if row.left_out]


def _left_out(invoice: SheetInvoice) -> list[LeftOut]:
    if invoice.left_out:
        tax = invoice.gstr1.tax + invoice.gstr1_cess
        return [LeftOut(_about(invoice), invoice.gstr1.value, tax)]
    rows = [totals_of([row]) for row in invoice.rows if row.left_out]
    return [LeftOut(_about(invoice), one.value, one.total_tax) for one in rows]


# --- What changed -------------------------------------------------------------------------


def _changed_rate(invoice: SheetInvoice) -> ChangedRate:
    """If only the tax is different, both rates are the same, so the tax is given too."""
    old, new = [Decimal(rate) for rate in invoice.old_rates], sorted(invoice.rates)
    if old != new:
        return ChangedRate(_about(invoice), write_rates(old), write_rates(new))
    before, after = invoice.register_tax, invoice.document.whole.tax
    if before == after:
        igst = bool(invoice.gstr1.igst)
        heads = ("CGST and SGST", "IGST") if igst else ("IGST", "CGST and SGST")
        return ChangedRate(_about(invoice), *heads)
    written = (f"Tax of {write_cell('value', tax)}" for tax in (before, after))
    return ChangedRate(_about(invoice), *written)


def _changes(invoice: SheetInvoice) -> list[ChangedValue]:
    """Everything that isn't as GSTR-1 has it, to the paisa, whoever changed it."""
    about, original = _about(invoice), invoice.original
    pairs = [
        (COLUMNS[name], name, getattr(original, name), getattr(invoice, name)) for name in DETAILS
    ]
    pairs += _amount_pairs(invoice.rows, invoice.parts)
    return _listed(about, pairs)


def _small_changes(invoice: SheetInvoice) -> list[ChangedValue]:
    """GSTR-1 has a total at each rate, so that's what the rows are compared with."""
    rates = {part.rate for part in invoice.parts} | {row.rate for row in invoice.rows}
    pairs = []
    for rate in sorted(rates, key=lambda rate: (rate is None, rate)):
        rows = [row for row in invoice.rows if row.rate == rate]
        part = part_at(invoice.parts, rate)
        at = " without a rate" if rate is None else f" at {write_rate(rate)}%"
        pairs += _amount_pairs(rows, [part] if part else [], at)
    return _listed(_about(invoice), pairs)


def _amount_pairs(rows: Sequence[SheetRow], at_rates: Sequence[AtRate], at: str = "") -> list:
    filed, ours = _signed("", *at_rates), totals_of(rows)
    return [
        (COLUMNS[name] + at, name, getattr(filed, name), getattr(ours, name))
        for name in ("value", *TAXES)
    ]


def _listed(about: About, pairs: Sequence[tuple]) -> list[ChangedValue]:
    return [
        ChangedValue(about, column, write_cell(name, old), write_cell(name, new))
        for column, name, old, new in pairs
        if old != new
    ]


def _hsns_given(used: Sequence[SheetInvoice]) -> list[GivenHsn]:
    found: dict[tuple, GivenHsn] = {}
    for invoice in used:
        for row in invoice.used_rows:
            if row.sources.get("hsn") not in (Source.TYPED, Source.SAVED_ANSWER):
                continue
            item = ", ".join(row.items)
            key = (item or row.id, row.hsn)
            before = found[key].rows if key in found else 0
            about = None if item else _about(invoice)
            found[key] = GivenHsn(item, about, row.hsn, before + 1)
    return list(found.values())


# --- What wasn't used ---------------------------------------------------------------------


def _other_tables(files: Sequence[ClaimFile]) -> list[OtherTable]:
    return [
        OtherTable(str(file.month), one["name"], one["documents"], Decimal(one["value"]))
        for file in files
        if file.kind is FileKind.GSTR_1
        for one in file.other_tables
    ]
