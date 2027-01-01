"""What the client reads before the JSON is made. Nothing in it can be changed here."""

from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.dates import financial_year
from app.core.document_type import DocumentType
from app.core.file_kind import FileKind
from app.core.money import ZERO, add_up, write_rate
from app.core.text import clean_text
from app.inward.eligibility import smaller_reduction
from app.inward.from_2b import TwoBInvoice, fill_details, is_covered
from app.inward.matching import MatchKind, dates_not_covered
from app.inward.review.columns import COLUMNS, DETAILS, TAXES
from app.inward.review.sheet import SheetInvoice
from app.inward.review.store import TABLES
from app.inward.totals import Totals as Compared
from app.readers.gstr_2b import B2B
from app.readers.register import Entry, group_items
from app.readers.register_lines import how_many_times
from app.review.cells import write_cell
from app.review.store import load_sheet
from app.setup.upload import list_files
from app.setup.uploaded_rows import list_documents, list_register_items
from app.storage.tables import Claim, ClaimFile

ORIGINAL_SHEET = {"B2BA": "B2B", "B2B-CDNRA": "B2B-CDNR"}  # which sheet each one amends


@dataclass(frozen=True)
class Totals:
    """Invoices and debit notes added, and credit notes subtracted."""

    value: Decimal = ZERO
    igst: Decimal = ZERO
    cgst: Decimal = ZERO
    sgst: Decimal = ZERO
    cess: Decimal = ZERO
    total_tax: Decimal = ZERO

    def plus(self, other: "Totals", times: int = 1) -> "Totals":
        names = (field.name for field in fields(self))
        return Totals(*(getattr(self, name) + times * getattr(other, name) for name in names))


@dataclass(frozen=True)
class About:
    """Which invoice a line of the summary is about."""

    name: str
    gstin: str
    type: str
    number: str
    date: date | None


@dataclass(frozen=True)
class LeftOut:
    about: About
    value: Decimal
    tax: Decimal


@dataclass(frozen=True)
class ChangedRate:
    about: About
    old: str  # such as "12%, 18%"
    new: str


@dataclass(frozen=True)
class CloseMatch:
    about: About
    register_number: str


@dataclass(frozen=True)
class Repeat:
    about: About
    times: int  # it's in the register


@dataclass(frozen=True)
class ChangedValue:
    about: About
    column: str
    old: str  # in 2B
    new: str  # in 1A


@dataclass(frozen=True)
class OnlyInRegister:
    party: str
    gstin: str
    number: str
    date: date | None
    value: Decimal
    tax: Decimal


@dataclass(frozen=True)
class OtherRows:
    """Rows of 2B that aren't used, such as a whole sheet, or SEZ invoices in B2B."""

    month: str
    sheet: str
    kind: str  # the invoice type, if only that type isn't used
    count: int


@dataclass(frozen=True)
class Amended:
    """An invoice of this claim that a later 2B sheet amends."""

    about: About
    month: str
    sheet: str


@dataclass(frozen=True)
class SmallerReduction:
    about: About
    full_tax: Decimal
    used: Decimal


@dataclass(frozen=True)
class CountedAsBlank:
    file: str
    sheet: str
    row: int
    column: str
    text: str


@dataclass(frozen=True)
class Part:
    """Some of the documents in 1A, added up without a minus sign."""

    documents: int
    totals: Totals


@dataclass(frozen=True)
class InwardSummary:
    invoices: int
    rows: int
    added: Part  # invoices and debit notes
    credit_notes: Part  # subtracted
    # In 2B, less left out, with what the client changed, is what's in 1A
    in_2b: Totals
    left_out_total: Totals
    changed_total: Totals
    in_1a: Totals
    eligible_itc: Decimal

    left_out: list[LeftOut]
    rates_changed: list[ChangedRate]
    close_matches: list[CloseMatch]
    repeats_removed: list[Repeat]
    values_changed: list[ChangedValue]
    only_in_register: list[OnlyInRegister]
    has_register: bool
    dates_not_covered: list[date]
    other_rows: list[OtherRows]
    amended: list[Amended]
    smaller_reductions: list[SmallerReduction]
    counted_as_blank: list[CountedAsBlank]


def summarise(session: Session, claim: Claim) -> InwardSummary:
    """For a claim without errors, as every invoice must be known to 2B."""
    sheet = list(load_sheet(session, TABLES, claim).values())
    files = list_files(session, claim)
    documents = list_documents(session, claim)
    items = list_register_items(session, claim, FileKind.REGISTER)
    used = [invoice for invoice in sheet if not invoice.left_out]

    in_2b = _total(_totals_2b(invoice) for invoice in sheet)
    left_out = _total(_totals_2b(invoice) for invoice in sheet if invoice.left_out)
    in_1a = _total(_totals_1a(invoice) for invoice in used)
    changed = in_1a.plus(in_2b, -1).plus(left_out)
    values_changed = [change for invoice in used for change in _changes(invoice)]
    if changed != Totals() and not values_changed:
        raise RuntimeError("1A differs from 2B, and nothing explains it")

    registers = [
        [item for item in items if item.file_id == file.id]
        for file in files
        if file.kind is FileKind.REGISTER
    ]
    covered = [TwoBInvoice.of(*pair) for pair in documents if is_covered(pair[0])]
    return InwardSummary(
        invoices=len(used),
        rows=sum(len(invoice.rows) for invoice in used),
        added=_part(invoice for invoice in used if _sign(invoice) == 1),
        credit_notes=_part(invoice for invoice in used if _sign(invoice) == -1),
        in_2b=in_2b,
        left_out_total=left_out,
        changed_total=changed,
        in_1a=in_1a,
        eligible_itc=add_up(*(_sign(i) * r.eligible_itc for i in used for r in i.rows)),
        left_out=[_left_out(invoice) for invoice in sheet if invoice.left_out],
        rates_changed=[_changed_rate(invoice) for invoice in used if invoice.old_rates],
        close_matches=[
            CloseMatch(_about(invoice), invoice.register_number)
            for invoice in used
            if invoice.match == MatchKind.CLOSE
        ],
        repeats_removed=[
            Repeat(_about(i), how_many_times(i.register_value, i.two_b.amounts.value))
            for i in used
            if i.totals == Compared.REPEAT_REMOVED
        ],
        values_changed=values_changed,
        only_in_register=_only_in_register(sheet, items),
        has_register=bool(registers),
        dates_not_covered=dates_not_covered(covered, registers) if registers else [],
        other_rows=_other_rows(files, documents),
        amended=_amended(files, used),
        smaller_reductions=_smaller_reductions(used),
        counted_as_blank=[CountedAsBlank(f.name, **cell) for f in files for cell in f.unread],
    )


def _about(invoice: SheetInvoice) -> About:
    return About(invoice.name, invoice.gstin, invoice.document_type, invoice.number, invoice.date)


# --- Totals -------------------------------------------------------------------------------


def _total(each: Iterable[Totals]) -> Totals:
    result = Totals()
    for one in each:
        result = result.plus(one)
    return result


def _part(invoices: Iterable[SheetInvoice]) -> Part:
    invoices = list(invoices)
    return Part(len(invoices), _total(_amounts_1a(invoice) for invoice in invoices))


def _sign(invoice: SheetInvoice) -> int:
    return -1 if invoice.document_type == DocumentType.CREDIT_NOTE else 1


def _totals_2b(invoice: SheetInvoice) -> Totals:
    two_b = invoice.two_b
    cess = two_b.cess or ZERO
    amounts = Totals(*two_b.amounts.each, cess, two_b.amounts.tax + cess)
    return Totals().plus(amounts, -1 if two_b.type is DocumentType.CREDIT_NOTE else 1)


def _amounts_1a(invoice: SheetInvoice) -> Totals:
    names = [field.name for field in fields(Totals)]
    return Totals(*(add_up(*(getattr(r, name) for r in invoice.rows)) for name in names))


def _totals_1a(invoice: SheetInvoice) -> Totals:
    return Totals().plus(_amounts_1a(invoice), _sign(invoice))


# --- What changed -------------------------------------------------------------------------


def _left_out(invoice: SheetInvoice) -> LeftOut:
    two_b = invoice.two_b
    tax = two_b.amounts.tax + (two_b.cess or ZERO)
    return LeftOut(_about(invoice), two_b.amounts.value, tax)


def _changed_rate(invoice: SheetInvoice) -> ChangedRate:
    old = [f"{write_rate(Decimal(rate))}%" if rate else "No rate" for rate in invoice.old_rates]
    new = sorted({row.rate for row in invoice.rows})
    return ChangedRate(
        _about(invoice), ", ".join(old), ", ".join(f"{write_rate(rate)}%" for rate in new)
    )


def _changes(invoice: SheetInvoice) -> list[ChangedValue]:
    """Everything that isn't as 2B has it, to the paisa, whoever changed it."""
    two_b, about = invoice.two_b, _about(invoice)
    details = fill_details(two_b)
    pairs = [(name, getattr(details, name), getattr(invoice, name)) for name in DETAILS]
    if invoice.name == details.name:  # else it's there already
        # The tool takes out " and /, which the utility doesn't allow
        pairs.append(("name", clean_text(two_b.document.name), invoice.name))
    ours = {name: add_up(*(getattr(row, name) for row in invoice.rows)) for name in _AMOUNTS}
    theirs = dict(zip(_AMOUNTS, (*two_b.amounts.each, two_b.cess or ZERO), strict=True))
    pairs += [(name, theirs[name], ours[name]) for name in _AMOUNTS]
    return [
        ChangedValue(about, COLUMNS[name], write_cell(name, old), write_cell(name, new))
        for name, old, new in pairs
        if old != new
    ]


_AMOUNTS = ("value", *TAXES)


def _smaller_reductions(sheet: Sequence[SheetInvoice]) -> list[SmallerReduction]:
    return [
        SmallerReduction(
            _about(invoice),
            two_b.amounts.tax + (two_b.cess or ZERO),
            add_up(*(row.eligible_itc for row in invoice.rows)),
        )
        for invoice in sheet
        if smaller_reduction(two_b := invoice.two_b) is not None
    ]


# --- What wasn't used ---------------------------------------------------------------------


def _only_in_register(sheet: Sequence[SheetInvoice], items: Sequence) -> list[OnlyInRegister]:
    entries, without_gstin = group_items(items)
    used = {
        _entry_key(document.gstin, invoice.register_number, document.date)
        for invoice in sheet
        if invoice.match
        for document, _ in [invoice.document]
    }
    unused = [e for e in entries if _entry_key(e.gstin, e.number, e.items[0].date) not in used]
    return [_register_entry(entry) for entry in (*unused, *without_gstin)]


def _entry_key(gstin: str, number: str, on: date | None) -> tuple:
    """An entry with no number was matched by its date."""
    if not number:
        return gstin, "", on
    return gstin, number, financial_year(on) if on else ""


def _register_entry(entry: Entry) -> OnlyInRegister:
    tax = entry.igst + entry.cgst + entry.sgst
    first = entry.items[0]
    return OnlyInRegister(first.party, entry.gstin, entry.number, entry.date, entry.value, tax)


def _other_rows(files: Sequence[ClaimFile], documents: Collection[tuple]) -> list[OtherRows]:
    whole = [
        OtherRows(str(file.month), sheet, "", count)
        for file in files
        for sheet, count in file.other_sheets.items()
    ]
    types = Counter(
        (month, document.sheet, document.invoice_type)
        for document, month in documents
        if not is_covered(document)
    )
    return whole + [
        OtherRows(str(month), sheet, kind, count) for (month, sheet, kind), count in types.items()
    ]


def _amended(files: Sequence[ClaimFile], sheet: Sequence[SheetInvoice]) -> list[Amended]:
    """The original number and date are compared with 2B's own, not with an edited one."""
    by_key: dict[tuple, SheetInvoice] = {}
    for invoice in sheet:
        document, _ = invoice.document
        by_key[_document_key(document.sheet, document.gstin, document.number, document.date)] = (
            invoice
        )
    found = []
    for file in files:
        for row in file.amendments:
            on = date.fromisoformat(row["date"]) if row["date"] else None
            original = ORIGINAL_SHEET.get(row["sheet"], B2B)
            if invoice := by_key.get(_document_key(original, row["gstin"], row["number"], on)):
                found.append(Amended(_about(invoice), str(file.month), row["sheet"]))
    return found


def _document_key(sheet: str, gstin: str, number: str, on: date | None) -> tuple:
    return sheet, gstin, number.upper(), financial_year(on) if on else ""
