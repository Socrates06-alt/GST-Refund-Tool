"""Every check on one invoice: its details, each row, and all its rows together."""

from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.core.amounts import Amounts
from app.core.dates import financial_year, write_date
from app.core.document_type import DocumentType
from app.core.hsn import check_hsn
from app.core.money import ZERO, add_up, agree, write_amount, write_rate
from app.core.source import Source
from app.inward.from_2b import TwoBInvoice, fill_details
from app.inward.matching import MatchKind
from app.inward.review.check_details import check_details
from app.inward.review.check_row import check_row
from app.inward.review.columns import COLUMNS, DETAILS, TAXES
from app.inward.review.context import Context
from app.inward.review.sheet import SheetInvoice, SheetRow
from app.inward.totals import Totals
from app.readers.register_lines import how_many_times
from app.review.marks import ROW, Choice, Mark, Option, RowMarks

MORE_THAN_ONCE = "Entered more than once?"
MAY_BE_REPEATED = "the invoice may be entered more than once"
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
    line = "Correct the GSTIN and number, or remove the row"
    return needed or [Mark("Not in 2B", line, "number")]


# --- Against 2B ---------------------------------------------------------------------------


def _totals(invoice: SheetInvoice, two_b: TwoBInvoice) -> list[Mark]:
    if is_wrong(two_b):
        return []  # 2B's own amounts have an error, so the corrected ones differ from it
    only_row = len(invoice.rows) == 1
    as_filled = _is_as_filled(invoice)
    if as_filled and invoice.totals == Totals.OTHER_HSN and (which := _which_hsn(invoice, two_b)):
        return [which]
    as_filled = as_filled and not invoice.use_2b
    if as_filled and invoice.totals in (Totals.MANY_TIMES, Totals.OTHER_HSN):
        why = (
            f"The register's entries for invoice {two_b.document.number} from this supplier add up "
            f"to {write_amount(invoice.register_value)}. That's {_times(invoice, two_b)} times "
            f"2B's {write_amount(two_b.amounts.value)}, so {MAY_BE_REPEATED}."
        )
        line = (
            f"Check the bill. If it was entered more than once, click {Choice.YES_USE_2B}. "
            "If not, correct the rows"
        )
        return [Mark(MORE_THAN_ONCE, line, "value", why, choices=(Choice.YES_USE_2B,))]

    if as_filled and only_row and invoice.totals == Totals.DIFFERENT:
        # The row has 2B's amounts, but the register has something else
        why = _against_2b("The register has", invoice.register_value, invoice.register_tax, two_b)
        line = f"1A must match 2B. Click {Choice.USE_2B}, or leave the invoice out"
        return [Mark("Doesn't add up to 2B", line, "value", why, choices=(Choice.USE_2B,))]
    return _difference(invoice, two_b, only_row=only_row)


def _times(invoice: SheetInvoice, two_b: TwoBInvoice) -> int:
    return how_many_times(invoice.register_value, two_b.amounts.value)


def _which_hsn(invoice: SheetInvoice, two_b: TwoBInvoice) -> Mark | None:
    """Each entry is the whole bill, so only one of their HSNs can be right."""
    categories = {row.hsn: row.category for row in reversed(invoice.rows)}
    hsns = list(dict.fromkeys(row.hsn for row in invoice.rows))
    options = tuple(Option(hsn, categories[hsn]) for hsn in hsns if not check_hsn(hsn))
    if len(hsns) < 2 or not options:
        return None
    *others, last = [hsn or "no HSN" for hsn in hsns]
    why = (
        f"The register has invoice {two_b.document.number} from this supplier "
        f"{_times(invoice, two_b)} times, with different HSNs: {', '.join(others)} and {last}. "
        f"Each is {write_amount(two_b.amounts.value)}, the same as 2B, so {MAY_BE_REPEATED}."
    )
    line = "Check the bill, and pick the HSN on it"
    return Mark(MORE_THAN_ONCE, line, "hsn", why, options=options, pick=Choice.KEEP_HSN)


def _difference(invoice: SheetInvoice, two_b: TwoBInvoice, *, only_row: bool) -> list[Mark]:
    rows, cess = Amounts.of(*invoice.rows), add_up(*(row.cess for row in invoice.rows))
    two_b_cess = two_b.cess or ZERO
    found = []
    if two_b_cess and not cess:
        has = write_amount(two_b_cess)
        why = f"2B has {has} of cess on this invoice, but no row here has any."
        line = "Type it on the row of the item that has cess"
        found = [Mark("Cess missing", line, "cess", why)]
    names = ("value", *TAXES)
    ours, theirs = (*rows.each, cess), (*two_b.amounts.each, two_b_cess)
    differ = [n for n, a, b in zip(names, ours, theirs, strict=True) if not agree(a, b)]
    if found and "cess" in differ:
        differ.remove("cess")
    if not differ:
        return found
    parts = []
    if differ != ["cess"]:
        who = "This row has" if only_row else "The rows of this invoice add up to"
        parts.append(_against_2b(who, rows.value, rows.tax, two_b))
    if "cess" in differ:
        parts.append(f"Cess is {write_amount(cess)} here and {write_amount(two_b_cess)} in 2B.")
    if only_row:
        choice, line = Choice.USE_2B, f"Correct it from the bill, or click {Choice.USE_2B}"
    else:
        # One of them may be an item of the register that isn't on the bill
        choice = Choice.REMOVE_ROW
        line = (
            "Correct the amounts from the bill, or add the item that's missing. "
            f"If this item isn't on the bill, click {Choice.REMOVE_ROW}"
        )
    why = " ".join(parts)
    return [*found, Mark("Doesn't add up to 2B", line, differ[0], why, choices=(choice,))]


def _against_2b(who_has: str, value: Decimal, tax: Decimal, two_b: TwoBInvoice) -> str:
    """Both amounts, and by how much they differ."""
    theirs = two_b.amounts
    differ = [
        f"the {name} is {write_amount(abs(less))} {'less' if less > 0 else 'more'}"
        for name, less in (("value", theirs.value - value), ("tax", theirs.tax - tax))
        if not agree(less, ZERO)
    ]
    if not differ:
        return f"{who_has} the same value and tax as 2B, but 2B has the tax as {_heads(theirs)}."
    return (
        f"{who_has} a value of {write_amount(value)} and tax of {write_amount(tax)}. "
        f"2B has a value of {write_amount(theirs.value)} and tax of {write_amount(theirs.tax)}. "
        f"So {' and '.join(differ)}."
    )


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
            why = (
                f"This row and row {ROW} have the same HSN, rate and category, so they must be one."
            )
            line = "Add this row's amounts to that one, then remove this row"
            return [Mark("Duplicate row", line, "hsn", why, other_row=other.id)]
    return []


# --- Against other invoices ---------------------------------------------------------------


def _clashes(invoice: SheetInvoice, others: Sequence[Other]) -> list[Mark]:
    found: dict[str, Mark] = {}
    for other in others:
        if not (invoice.date and other.date):
            continue
        if financial_year(invoice.date) != financial_year(other.date):
            continue
        place = f"the {other.claim} claim" if other.claim else f"row {ROW}"
        other_row = None if other.claim else other.first_row
        if invoice.document_type == other.document_type:
            why = (
                f"The same invoice, with this GSTIN and number, is also in {place}. "
                "It can be claimed only once."
            )
            line = f"Leave {'this one' if other.claim else 'one of them'} out"
            mark = Mark("Same invoice twice", line, "number", why, other_row=other_row)
        elif {invoice.document_type, other.document_type} == {
            DocumentType.CREDIT_NOTE,
            DocumentType.DEBIT_NOTE,
        }:
            ours, theirs = invoice.document_type.lower(), other.document_type.lower()
            why = f"This {ours} has the same number as the {theirs} in {place}, from this supplier."
            line = "Correct the number that's wrong, or leave one of them out"
            if other.claim:
                line = "Correct this number, or leave this one out"
            mark = Mark("Same note number", line, "number", why, other_row=other_row)
        else:
            continue
        found.setdefault(mark.name, mark)
    return list(found.values())


# --- Notes --------------------------------------------------------------------------------


def _notes(invoice: SheetInvoice, two_b: TwoBInvoice) -> list[Mark]:
    notes = []
    if invoice.match == MatchKind.CLOSE:
        why = (
            f"2B has this invoice as {two_b.document.number}. The register has "
            f"{invoice.register_number or 'no number'} from the same supplier, with the same date "
            "and amounts, so the tool took them as the same bill."
        )
        line = f"If they're two different bills, click {Choice.REMOVE_MATCH}. If not, do nothing"
        notes.append(Mark("Close match", line, "hsn", why, choices=(Choice.REMOVE_MATCH,)))
    if invoice.totals == Totals.REPEAT_REMOVED:
        times = _times(invoice, two_b)
        why = (
            f"The register has invoice {two_b.document.number} from this supplier {times} times, "
            "with the same items each time. They add up to "
            f"{write_amount(invoice.register_value)}, and 2B has "
            f"{write_amount(two_b.amounts.value)}, so the tool used it once."
        )
        extra = "entry" if times == 2 else "entries"
        line = f"Nothing to do here. Remove the extra {extra} from your books"
        notes.append(Mark("Repeat removed", line, "value", why))
    if len(invoice.old_rates) > 1 and (used := _rate_used(invoice)):
        rates = [f"{write_rate(Decimal(r))}%" if r else "no rate" for r in invoice.old_rates]
        why = (
            "The tax is different in the register and in 2B. The register has "
            f"{write_amount(invoice.register_tax)}, with items at {', '.join(rates[:-1])} and "
            f"{rates[-1]}. 2B has {write_amount(two_b.amounts.tax)}, which is {used} on "
            f"everything. 1A must match 2B, so the tool put {used} on every item."
        )
        line = (
            f"Check the bill. If every item is at {used}, do nothing. "
            "If not, ask the supplier to correct their GSTR-1"
        )
        notes.append(Mark("2B's rate used", line, "rate", why))
    original = fill_details(two_b)
    changed = [name for name in DETAILS if getattr(invoice, name) != getattr(original, name)]
    if changed:
        was, now = (_as_text(getattr(one, changed[0])) for one in (original, invoice))
        why = f"{COLUMNS[changed[0]]} is {was} in 2B, and was changed here to {now}."
        if more := len(changed) - 1:
            why += f" {more} more {'details were' if more > 1 else 'detail was'} changed too."
        line = f"If that's right, do nothing. If not, click {Choice.PUT_BACK_DETAILS}"
        choices = (Choice.PUT_BACK_DETAILS,)
        notes.append(Mark("Changed from 2B", line, changed[0], why, choices=choices))
    return notes


def _rate_used(invoice: SheetInvoice) -> str:
    """2B's rate, from a row that still has it."""
    rates = (row.rate for row in invoice.rows if row.sources.get("rate") == Source.TWO_B)
    rate = next(rates, None)
    return "" if rate is None else f"{write_rate(rate)}%"


def _as_text(value: date | str | None) -> str:
    return (write_date(value) if isinstance(value, date) else value) or "blank"


def _is_for(note: Mark, row: SheetRow) -> bool:
    """ "2B's rate used" is only for the rows that still have it."""
    return note.field != "rate" or row.sources.get("rate") == Source.TWO_B
