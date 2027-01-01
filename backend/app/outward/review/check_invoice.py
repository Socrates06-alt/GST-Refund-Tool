"""Checks a whole outward document: against GSTR-1, and against the client's other documents."""

from collections.abc import Hashable, Sequence
from datetime import date
from decimal import Decimal

from app.core.amounts import Amounts
from app.core.dates import write_date
from app.core.money import write_amount, write_rate
from app.core.source import Source
from app.outward.from_gstr1 import Part
from app.outward.matching import MatchKind
from app.outward.review.check_row import Context, check_row
from app.outward.review.columns import COLUMNS, DETAILS
from app.outward.review.sheet import SheetInvoice, SheetRow
from app.outward.totals import Totals, part_at
from app.readers.register_lines import how_many_times
from app.review.check_details import check_date, check_document_type, number_finding
from app.review.compare import differing, has_wrong_amounts, say_cess, say_difference
from app.review.marks import Choice, Mark, RowMarks
from app.review.others import Other, check_alike, check_clashes

DIFFERENT = "Doesn't add up to GSTR-1"
SMALL_DIFFERENT = "B2C-Small doesn't add up"
TWICE = "The same invoice number is also in {place}."
NO_TYPE = "GSTR-1 doesn't say if this is a credit note or a debit note."
PLACES = {name: place for place, name in enumerate(COLUMNS)}


def check_invoice(
    invoice: SheetInvoice, others: Sequence[Other], context: Context
) -> list[RowMarks]:
    """The errors and notes of each row, in the same order. The first error is shown in Status."""
    if invoice.left_out:
        return [RowMarks() for _ in invoice.rows]
    if invoice.is_small:
        return [_small_row(invoice, row, context) for row in invoice.rows]
    details = _details(invoice, context)
    whole = [*_totals(invoice), *check_clashes(invoice, others, twice=TWICE)]
    notes = _notes(invoice)
    return [
        RowMarks(
            [*_cells(details, check_row(invoice, row, context)), *_alike(invoice, row), *whole],
            [note for note in notes if _is_for(note, row)],
        )
        for row in invoice.rows
    ]


def _cells(*found: Sequence[Mark]) -> list[Mark]:
    return sorted((mark for marks in found for mark in marks), key=lambda m: PLACES[m.field])


def _details(invoice: SheetInvoice, context: Context) -> list[Mark]:
    found = [
        _supply_type(invoice),
        check_document_type(invoice, NO_TYPE),
        number_finding(invoice.number),
        check_date(invoice, context.last_month, context.today),
    ]
    return [mark for mark in found if mark]


def _supply_type(invoice: SheetInvoice) -> Mark | None:
    if invoice.supply_type:
        return None
    line = "Pick B2B if the buyer has a GSTIN, or B2C-Large if not"
    why = "1A needs to know who this was sold to, and this cell is blank."
    return Mark("Supply type missing", line, "supply_type", why)


def alike_key(row: SheetRow) -> Hashable | None:
    """Two rows with the same key must become one. None until the row is filled enough."""
    filled = row.hsn and row.rate is not None and row.value is not None
    return (row.hsn, row.rate) if filled else None


def _alike(invoice: SheetInvoice, row: SheetRow) -> list[Mark]:
    return check_alike(invoice.used_rows, row, alike_key, "HSN and rate")


# --- Against GSTR-1 -----------------------------------------------------------------------


def one_row_each(invoice: SheetInvoice) -> bool:
    """Each rate has one row, so GSTR-1's amounts can be put in them as they are."""
    return sorted(row.rate for row in invoice.rows if row.rate is not None) == sorted(
        invoice.rates
    ) and len(invoice.rows) == len(invoice.parts)


def _totals(invoice: SheetInvoice) -> list[Mark]:
    if any(row.rate is None for row in invoice.rows):
        return []  # the tax waits for the rate
    theirs, their_cess = invoice.gstr1, invoice.gstr1_cess
    value = theirs.value if all(part.has_value for part in invoice.parts) else None
    if has_wrong_amounts(value, theirs):
        return []  # so the corrected ones differ from it
    differ, ours, cess = differing(invoice.rows, theirs, their_cess)
    found = []
    if their_cess and not cess:
        why = f"GSTR-1 has {write_amount(their_cess)} of cess on this, but no row here has any."
        line = "Type it on the row of the item that has cess"
        found = [Mark("Cess missing", line, "cess", why)]
        differ = [name for name in differ if name != "cess"]
    if not differ:
        return found
    who = "This row has" if len(invoice.rows) == 1 else "The rows of this invoice add up to"
    why = _why(who, ours, cess, theirs, their_cess, differ)
    line, choices = "Correct the rows from the bill", ()
    if one_row_each(invoice):
        line, choices = (
            f"Click {Choice.USE_GSTR1}, or correct it from the bill",
            (Choice.USE_GSTR1,),
        )
    elif len(invoice.rows) > 1:
        line += f". If this item isn't on the bill, click {Choice.REMOVE_ROW}"
        choices = (Choice.REMOVE_ROW,)
    return [*found, Mark(DIFFERENT, line, differ[0], why, choices=choices)]


def _why(
    who: str,
    ours: Amounts,
    cess: Decimal,
    theirs: Amounts,
    their_cess: Decimal,
    differ: Sequence[str],
) -> str:
    parts = []
    if [*differ] != ["cess"]:
        parts.append(say_difference("GSTR-1", who, ours.value, ours.tax, theirs))
    if "cess" in differ:
        parts.append(say_cess("GSTR-1", cess, their_cess))
    return " ".join(parts)


# --- B2C-Small ----------------------------------------------------------------------------


def _small_row(invoice: SheetInvoice, row: SheetRow, context: Context) -> RowMarks:
    if row.left_out:
        return RowMarks()
    part = part_at(invoice.parts, row.rate)
    if part and part.amounts.value < 0:
        returned = write_amount(part.amounts.value)
        why = (
            f"At {write_rate(part.rate)}%, returns were more than sales, so GSTR-1's total is "
            f"{returned}. 1A doesn't take minus amounts."
        )
        return RowMarks([Mark("Minus amount", "Leave this row out", "value", why)])
    found = _cells(check_row(invoice, row, context))
    found += _alike(invoice, row)
    if row.rate is not None:
        found += _small_totals(invoice, row.rate, part)
    if row is next(iter(invoice.used_rows)):
        found += _rates_gone(invoice)
    return RowMarks(found)


def _small_totals(invoice: SheetInvoice, rate: Decimal, part: Part | None) -> list[Mark]:
    """Those left out count too, or the others at this rate would seem to be wrong."""
    rows = [row for row in invoice.rows if row.rate == rate]
    part = part or Part(rate, Amounts())
    their_cess = part.cess or Decimal(0)
    differ, ours, cess = differing(rows, part.amounts, their_cess)
    if not differ:
        return []
    who = f"At {write_rate(rate)}%, this row has"
    if len(rows) > 1:
        who = f"At {write_rate(rate)}%, the rows add up to"
    why = _why(who, ours, cess, part.amounts, their_cess, differ)
    if len(rows) == 1 and part.amounts.value:
        line, choices = f"Click {Choice.USE_GSTR1}", (Choice.USE_GSTR1,)
    else:
        line = "Reduce the row of the item that was returned, or upload the missing sales register"
        choices = ()
    return [Mark(SMALL_DIFFERENT, line, differ[0], why, choices=choices)]


def _rates_gone(invoice: SheetInvoice) -> list[Mark]:
    """After a change of rate, GSTR-1 may have one that no row has any more."""
    gone = [rate for rate in invoice.rates if all(row.rate != rate for row in invoice.rows)]
    if not gone or any(row.rate is None for row in invoice.rows):
        return []
    rates = " and ".join(f"{write_rate(rate)}%" for rate in gone)
    line = f"Add a row at {rates}, or correct the rate of a row"
    why = f"GSTR-1 has B2C-Small at {rates}, but no row here does."
    return [Mark(SMALL_DIFFERENT, line, "rate", why)]


# --- Notes --------------------------------------------------------------------------------


def _notes(invoice: SheetInvoice) -> list[Mark]:
    notes, number = [], invoice.original.number
    if invoice.match == MatchKind.CLOSE:
        who = "the same buyer and amounts" if invoice.gstin else "the same amounts"
        why = (
            f"GSTR-1 has this invoice as {number}. The register has {invoice.register_number}, "
            f"with {who}, so the tool took them as the same bill."
        )
        line = f"If they're two different bills, click {Choice.REMOVE_MATCH}. If not, do nothing"
        notes.append(Mark("Close match", line, "hsn", why, choices=(Choice.REMOVE_MATCH,)))
    if invoice.totals == Totals.REPEAT_REMOVED:
        whole = invoice.document.whole.value
        times = how_many_times(invoice.register_value, whole)
        why = (
            f"The register has this invoice {times} times, with the same items each time. They "
            f"add up to {write_amount(invoice.register_value)}, and GSTR-1 has "
            f"{write_amount(whole)}, so the tool used it once."
        )
        extra = "entry" if times == 2 else "entries"
        line = f"Nothing to do here. Remove the extra {extra} from your books"
        notes.append(Mark("Repeat removed", line, "value", why))
    if invoice.old_rates:
        why = f"{_old_tax(invoice)} 1A must match GSTR-1, so the tool used that."
        line = "Nothing to do here. Check the rate in your books"
        notes.append(Mark("GSTR-1's tax used", line, "rate", why))
    if invoice.match and invoice.register_gstin != invoice.gstin:
        has = "another GSTIN" if invoice.register_gstin else "no GSTIN"
        why = f"The register has {has} for this buyer than GSTR-1. 1A doesn't need it."
        if not invoice.register_gstin:
            why = "The register has no GSTIN for this buyer, but GSTR-1 does. 1A doesn't need it."
        elif not invoice.gstin:
            why = "The register has a GSTIN for this buyer, but GSTR-1 doesn't. 1A doesn't need it."
        line = "Nothing to do here. Correct it in your books"
        notes.append(Mark("Buyer's GSTIN differs", line, "number", why))
    if changed := _changed(invoice):
        notes.append(changed)
    return notes


def _old_tax(invoice: SheetInvoice) -> str:
    """The rates if they differ, or else the tax itself."""
    old, new = ([Decimal(rate) for rate in invoice.old_rates], sorted(invoice.rates))
    if old != new:
        before, after = (" and ".join(f"{write_rate(r)}%" for r in rates) for rates in (old, new))
        return f"The register has this invoice at {before}. GSTR-1 has {after}."
    before, after = write_amount(invoice.register_tax), write_amount(invoice.document.whole.tax)
    if before == after:
        return "The register has this tax as IGST or as CGST and SGST, and GSTR-1 as the other."
    return f"The register has tax of {before} on this invoice. GSTR-1 has {after}."


def _changed(invoice: SheetInvoice) -> Mark | None:
    original = invoice.original
    changed = [name for name in DETAILS if getattr(invoice, name) != getattr(original, name)]
    if not changed:
        return None
    was, now = (_as_text(getattr(one, changed[0])) for one in (original, invoice))
    why = f"{COLUMNS[changed[0]]} is {was} in GSTR-1, and was changed here to {now}."
    if more := len(changed) - 1:
        why += f" {more} more {'details were' if more > 1 else 'detail was'} changed too."
    line = f"If that's right, do nothing. If not, click {Choice.PUT_BACK_GSTR1}"
    return Mark("Changed from GSTR-1", line, changed[0], why, choices=(Choice.PUT_BACK_GSTR1,))


def _as_text(value: date | str | None) -> str:
    return (write_date(value) if isinstance(value, date) else value) or "blank"


def _is_for(note: Mark, row: SheetRow) -> bool:
    """ "GSTR-1's tax used" is only for the rows that still have its rate."""
    return note.field != "rate" or row.sources.get("rate") == Source.GSTR_1
