"""Every check on one invoice: its details, each row, and all its rows together."""

from collections.abc import Hashable, Sequence
from datetime import date
from decimal import Decimal

from app.core.dates import write_date
from app.core.document_type import DocumentType
from app.core.hsn import check_hsn
from app.core.money import ZERO, add_up, agree, write_amount, write_rate
from app.core.source import Source
from app.inward.from_2b import TwoBInvoice, fill_details
from app.inward.matching import MatchKind
from app.inward.review.bill import can_use_bill, claims_more, uses_bill
from app.inward.review.check_details import check_details
from app.inward.review.check_row import check_row
from app.inward.review.columns import COLUMNS, DETAILS
from app.inward.review.context import Context
from app.inward.review.sheet import SheetInvoice, SheetRow
from app.inward.totals import Totals
from app.readers.register_lines import how_many_times
from app.review.compare import (
    differing,
    has_wrong_amounts,
    heads_of,
    say_cess,
    say_difference,
)
from app.review.marks import Choice, Mark, Option, RowMarks
from app.review.others import Other, check_alike, check_clashes

NOT_2B = "Doesn't add up to 2B"
MORE_THAN_ONCE = "Entered more than once?"
MAY_BE_REPEATED = "the invoice may be entered more than once"
TWICE = (
    "The same invoice, with this GSTIN and number, is also in {place}. It can be claimed only once."
)
PLACES = {name: place for place, name in enumerate(COLUMNS)}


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
    whole = [
        *_totals(invoice, two_b),
        *check_clashes(invoice, others, twice=TWICE, whose=", from this supplier"),
    ]
    notes = _notes(invoice, two_b)
    result = []
    for row in invoice.rows:
        cells = sorted([*details, *check_row(invoice, row, context)], key=_place)
        errors = [
            *cells,
            *check_alike(invoice.rows, row, alike_key, "HSN, rate and category"),
            *whole,
        ]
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
        return [_register_differs(invoice, two_b)]
    return _difference(invoice, two_b, only_row=only_row)


def _register_differs(invoice: SheetInvoice, two_b: TwoBInvoice) -> Mark:
    """The row has 2B's amounts, but the register has something else."""
    theirs, register = two_b.amounts, (invoice.register_value, invoice.register_tax)
    why = say_difference("2B", "The register has", *register, theirs)
    name = NOT_2B
    line = (
        f"Check the bill. If 2B is right, click {Choice.USE_2B}. "
        "If the bill has the register's amounts, type them in this row"
    )
    if claims_more(two_b, register, (theirs.value, theirs.tax)):
        name, reason = _beyond_2b(two_b)
        why = f"{why} {reason}"
        line = f"Click {Choice.USE_2B}, or leave the invoice out"
    return Mark(name, line, "value", why, choices=(Choice.USE_2B,))


def _beyond_2b(two_b: TwoBInvoice) -> tuple[str, str]:
    """The error if it would claim more than 2B, and why that isn't allowed."""
    if two_b.type is DocumentType.CREDIT_NOTE:
        return "Less than 2B", (
            "A credit note reduces the ITC, so with less than 2B, 1A would claim too much."
        )
    return "More than 2B", "The refund is only for what's in 2B, so 1A can't have more."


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
    """The rows are to equal 2B, unless the client confirms that the bill has less."""
    if uses_bill(invoice):
        return []
    theirs, two_b_cess = two_b.amounts, two_b.cess or ZERO
    differ, rows, cess = differing(invoice.rows, theirs, two_b_cess)
    allowed = can_use_bill(invoice)
    found = []
    if two_b_cess and not cess:
        differ = [name for name in differ if name != "cess"]
        has = write_amount(two_b_cess)
        why = f"2B has {has} of cess on this invoice, but no row here has any."
        line, choices = "Type it on the row of the item that has cess", ()
        if allowed and not differ:
            line += f". If the bill has no cess, click {Choice.USE_BILL}"
            choices = (Choice.USE_BILL,)
        found = [Mark("Cess missing", line, "cess", why, choices=choices)]
    if not differ:
        return found
    parts = []
    if differ != ["cess"]:
        who = "This row has" if only_row else "The rows of this invoice add up to"
        parts.append(say_difference("2B", who, rows.value, rows.tax, theirs))
        other_head = rows.tax and bool(rows.igst) != bool(theirs.igst)
        if other_head and not (agree(rows.value, theirs.value) and agree(rows.tax, theirs.tax)):
            parts.append(f"2B has the tax as {heads_of(theirs)}.")
    if "cess" in differ:
        parts.append(say_cess("2B", cess, two_b_cess))

    name = NOT_2B
    ours = rows.value, rows.tax, cess if "cess" in differ else two_b_cess
    if beyond := claims_more(two_b, ours, (theirs.value, theirs.tax, two_b_cess)):
        name, reason = _beyond_2b(two_b)
        parts.append(reason)
    line = _how_to_correct(two_b, beyond=beyond, allowed=allowed, only_row=only_row)
    # One of several rows may be an item of the register that isn't on the bill
    choices = (Choice.USE_2B if only_row else Choice.REMOVE_ROW,)
    if allowed:
        choices = (Choice.USE_BILL, *choices)
    return [*found, Mark(name, line, differ[0], " ".join(parts), choices=choices)]


def _how_to_correct(two_b: TwoBInvoice, *, beyond: bool, allowed: bool, only_row: bool) -> str:
    bill_is_more = beyond and two_b.type is not DocumentType.CREDIT_NOTE
    if only_row:
        if allowed:
            return (
                f"Check the bill. If it has the amounts here, click {Choice.USE_BILL}. "
                f"If an item is missing, add it. If 2B is right, click {Choice.USE_2B}"
            )
        if bill_is_more:
            return (
                f"Correct it from the bill. If the bill has more too, click {Choice.USE_2B}, "
                "and ask the supplier to correct their GSTR-1"
            )
        return f"Correct it from the bill, or click {Choice.USE_2B}"
    remove = f"If this item isn't on the bill, click {Choice.REMOVE_ROW}"
    if bill_is_more:
        return (
            f"Correct the amounts from the bill. {remove}. If the bill has more too, reduce the "
            "rows to 2B's amounts, and ask the supplier to correct their GSTR-1"
        )
    line = f"Correct the amounts from the bill, or add the item that's missing. {remove}"
    if allowed:
        line += f". If the rows are the same as the bill, click {Choice.USE_BILL}"
    return line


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
    return has_wrong_amounts(two_b.document.value, two_b.amounts)


# --- Rows of the same invoice -------------------------------------------------------------


def alike_key(row: SheetRow) -> Hashable | None:
    """Two rows with the same key must become one. None until the row is filled enough."""
    if not (row.hsn and row.rate is not None and row.category and row.value is not None):
        return None
    return row.hsn, row.rate, row.category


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
    if uses_bill(invoice) and (note := _bill_used(invoice, two_b)):
        notes.append(note)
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


def _bill_used(invoice: SheetInvoice, two_b: TwoBInvoice) -> Mark | None:
    two_b_cess = two_b.cess or ZERO
    differ, rows, cess = differing(invoice.rows, two_b.amounts, two_b_cess)
    if not differ:
        return None
    parts = []
    if differ != ["cess"]:
        parts.append(say_difference("2B", "1A has", rows.value, rows.tax, two_b.amounts))
    if "cess" in differ:
        parts.append(say_cess("2B", cess, two_b_cess))
    parts.append("You confirmed that 2B is wrong, so 1A has the bill's amounts.")
    only_row = len(invoice.rows) == 1
    undo = f"click {Choice.USE_2B}" if only_row else "correct the rows"
    line = f"Ask the supplier to correct their GSTR-1. If 2B is right, {undo}"
    choices = (Choice.USE_2B,) if only_row else ()
    return Mark("Bill's amounts used", line, "value", " ".join(parts), choices=choices)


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
