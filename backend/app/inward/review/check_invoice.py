"""Every check on one invoice: its details, each row, and all its rows together."""

from collections.abc import Hashable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from app.core.dates import financial_year, write_date
from app.core.document_type import DocumentType
from app.core.money import ZERO, add_up, agree, write_amount, write_rate
from app.core.source import Source
from app.inward.amounts import Amounts
from app.inward.from_2b import TwoBInvoice, fill_details
from app.inward.matching import MatchKind
from app.inward.review.check_details import check_details
from app.inward.review.check_row import check_row
from app.inward.review.columns import COLUMNS, DETAILS, TAXES
from app.inward.review.context import Context
from app.inward.review.marks import ROW, Choice, Mark, RowMarks
from app.inward.review.sheet import SheetInvoice, SheetRow
from app.inward.totals import Totals

PLACES = {name: place for place, name in enumerate(COLUMNS)}


@dataclass(frozen=True)
class Other:
    """Another invoice with the same GSTIN and number, not left out."""

    document_type: str
    date: date | None
    first_row: int
    claim: str = ""  # its months, if it's in another claim of this client


def check_invoice(
    invoice: SheetInvoice, others: Sequence[Other], context: Context
) -> list[RowMarks]:
    """The errors and notes of each row, in the same order. The first error is shown in Status."""
    if invoice.left_out:
        return [RowMarks() for _ in invoice.rows]
    details = check_details(invoice, context)
    two_b = invoice.two_b
    if two_b is None:
        return [RowMarks(_not_in_2b(details)) for _ in invoice.rows]
    whole = [*_totals(invoice, two_b), *_clashes(invoice, others)]
    notes = _notes(invoice, two_b)
    result = []
    for row in invoice.rows:
        cells = sorted([*details, *check_row(invoice, row, context)], key=_place)
        errors = [*cells, *_alike(invoice, row), *whole]
        result.append(RowMarks(errors, [note for note in notes if _is_for(note, row)]))
    return result


def _place(mark: Mark) -> int:
    return PLACES[mark.field]


def _not_in_2b(details: Sequence[Mark]) -> list[Mark]:
    """The rest waits until the invoice is known, as 2B gives most of it."""
    needed = [mark for mark in details if mark.field in ("gstin", "number")]
    line = "Check the GSTIN and number, or remove the row"
    return needed or [Mark("Not in 2B", line, "number")]


# --- Against 2B ---------------------------------------------------------------------------


def _totals(invoice: SheetInvoice, two_b: TwoBInvoice) -> list[Mark]:
    if is_wrong(two_b):
        return []  # 2B's own amounts have an error, so the corrected ones differ from it
    only_row = len(invoice.rows) == 1
    as_filled = not invoice.use_2b and _is_as_filled(invoice)
    if as_filled and invoice.totals == Totals.DOUBLE:
        line = "The register shows double the 2B amount"
        return [Mark("Entered twice?", line, "value", choices=(Choice.ENTERED_TWICE,))]

    if as_filled and only_row and invoice.totals == Totals.DIFFERENT:
        # The row has 2B's amounts, but the register has something else
        value = _less_or_more("Register's value", two_b.amounts.value - invoice.register_value)
        tax = _less_or_more("Register's tax", two_b.amounts.tax - invoice.register_tax)
        line = ". ".join(filter(None, [value, tax])) or f"2B has {_heads(two_b.amounts)}"
        return [Mark("Doesn't add up to 2B", line, "value", choices=(Choice.USE_2B,))]
    # With several rows, one of them may be an item of the register that isn't on the bill
    return _difference(invoice, two_b, (Choice.USE_2B if only_row else Choice.REMOVE_ROW,))


def _difference(
    invoice: SheetInvoice, two_b: TwoBInvoice, choices: tuple[Choice, ...]
) -> list[Mark]:
    rows, cess = Amounts.of(*invoice.rows), add_up(*(row.cess for row in invoice.rows))
    two_b_cess = two_b.cess or ZERO
    if two_b_cess and not cess:
        line = f"2B has {write_amount(two_b_cess)}. Type it on the right item's row"
        found = [Mark("Cess missing", line, "cess")]
    else:
        found = []
    names = ("value", *TAXES)
    ours, theirs = (*rows.each, cess), (*two_b.amounts.each, two_b_cess)
    differ = [n for n, a, b in zip(names, ours, theirs, strict=True) if not agree(a, b)]
    if found and "cess" in differ:
        differ.remove("cess")
    if not differ:
        return found
    parts = [
        _less_or_more("Value", two_b.amounts.value - rows.value),
        _less_or_more("Tax", two_b.amounts.tax - rows.tax),
        _less_or_more("Cess", two_b_cess - cess) if "cess" in differ else "",
    ]
    line = ". ".join(filter(None, parts)) or f"2B has {_heads(two_b.amounts)}"
    return [*found, Mark("Doesn't add up to 2B", line, differ[0], choices=choices)]


def _less_or_more(what: str, less: Decimal) -> str:
    if agree(less, ZERO):
        return ""
    return f"{what} is {write_amount(abs(less))} {'less' if less > 0 else 'more'}"


def _heads(amounts: Amounts) -> str:
    return "IGST" if amounts.igst else "CGST and SGST"


def _is_as_filled(invoice: SheetInvoice) -> bool:
    """The client hasn't changed an amount, or added or removed a row."""
    typed = ("value", "igst", "cgst", "sgst")
    if any(row.added or any(map(row.is_typed, typed)) for row in invoice.rows):
        return False
    if invoice.rows[0].sources.get("value") == Source.TWO_B:
        return True  # it always had one row, with 2B's amounts
    return add_up(*(row.value for row in invoice.rows)) == invoice.register_value


def is_wrong(two_b: TwoBInvoice) -> bool:
    """2B's own amounts have an error, such as CGST and SGST that differ."""
    amounts = two_b.amounts
    return (
        two_b.document.value is None
        or min(amounts.each) < 0
        or not amounts.tax
        or amounts.tax > amounts.value
        or bool(amounts.igst and (amounts.cgst or amounts.sgst))
        or bool(amounts.cgst) != bool(amounts.sgst)
        or not agree(amounts.cgst, amounts.sgst)
    )


# --- Rows of the same invoice -------------------------------------------------------------


def alike_key(row: SheetRow) -> Hashable | None:
    """Two rows with the same key must become one. None until the row is filled enough."""
    if not (row.hsn and row.rate is not None and row.category and row.value is not None):
        return None
    return row.hsn, row.rate, row.category


def _alike(invoice: SheetInvoice, row: SheetRow) -> list[Mark]:
    """Rows that are alike are joined at once, so this is only for safety."""
    key = alike_key(row)
    for other in invoice.rows:
        if key and other is not row and alike_key(other) == key:
            line = f"Row {ROW} has the same HSN, rate and category"
            return [Mark("Duplicate row", line, "hsn", other_row=other.id)]
    return []


# --- Against other invoices ---------------------------------------------------------------


def _clashes(invoice: SheetInvoice, others: Sequence[Other]) -> list[Mark]:
    found: dict[str, Mark] = {}
    for other in others:
        if not (invoice.date and other.date):
            continue
        if financial_year(invoice.date) != financial_year(other.date):
            continue
        if invoice.document_type == other.document_type:
            line = f"It's also in row {ROW}. Leave one out"
            mark = Mark("Same invoice twice", line, "number", other_row=other.first_row)
            if other.claim:
                line = f"It's in the claim for {other.claim}. Leave it out"
                mark = replace(mark, line=line, other_row=None)
        elif {invoice.document_type, other.document_type} == {
            DocumentType.CREDIT_NOTE,
            DocumentType.DEBIT_NOTE,
        }:
            line = f"Row {ROW} has it too. Correct one, or leave it out"
            mark = Mark("Same note number", line, "number", other_row=other.first_row)
            if other.claim:
                line = f"The claim for {other.claim} has it too. Correct it, or leave it out"
                mark = replace(mark, line=line, other_row=None)
        else:
            continue
        found.setdefault(mark.name, mark)
    return list(found.values())


# --- Notes --------------------------------------------------------------------------------


def _notes(invoice: SheetInvoice, two_b: TwoBInvoice) -> list[Mark]:
    notes = []
    if invoice.match == MatchKind.CLOSE:
        line = f"Register has {invoice.register_number or 'no number'}, same date and amounts"
        notes.append(Mark("Close match", line, "hsn", choices=(Choice.REMOVE_MATCH,)))
    if len(invoice.old_rates) > 1:
        rates = [f"{write_rate(Decimal(r))}%" if r else "no rate" for r in invoice.old_rates]
        line = f"Register has {', '.join(rates[:-1])} and {rates[-1]}. Check the bill"
        notes.append(Mark("2B's rate used", line, "rate"))
    original = fill_details(two_b)
    changed = [name for name in DETAILS if getattr(invoice, name) != getattr(original, name)]
    if changed:
        first = getattr(original, changed[0])
        line = f"2B has {write_date(first) if isinstance(first, date) else first or 'it blank'}"
        if len(changed) > 1:
            line += f", and {len(changed) - 1} more"
        choices = (Choice.PUT_BACK_DETAILS,)
        notes.append(Mark("Changed from 2B", line, changed[0], choices=choices))
    return notes


def _is_for(note: Mark, row: SheetRow) -> bool:
    """ "2B's rate used" is only for the rows that still have it."""
    return note.field != "rate" or row.sources.get("rate") == Source.TWO_B
