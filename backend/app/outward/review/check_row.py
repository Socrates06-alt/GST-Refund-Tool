"""Checks the columns that each outward row has for itself."""

from dataclasses import dataclass
from datetime import date

from app.core.dates import Month
from app.core.money import write_rate
from app.outward.from_gstr1 import SupplyType
from app.outward.review.columns import AMOUNTS, COLUMNS
from app.outward.review.sheet import SheetInvoice, SheetRow
from app.outward.review.suggestions import Suggestions, several_in_register
from app.review.check_amounts import (
    FROM_BILL,
    NUMBERS_ONLY,
    check_amounts,
    check_value_and_taxes,
)
from app.review.marks import Mark, Option
from app.setup.wording import hsn_finding

CHOOSE = "Choose the HSN"


@dataclass(frozen=True)
class Context:
    """What the checks need to know besides the document itself."""

    last_month: Month  # of the claim
    today: date
    suggestions: Suggestions


def check_row(invoice: SheetInvoice, row: SheetRow, context: Context) -> list[Mark]:
    rate = _rate(invoice, row)
    bad_amounts = check_amounts(row, AMOUNTS, COLUMNS)
    unclear = {mark.field for mark in bad_amounts}
    amounts = check_value_and_taxes(
        row,
        unclear,
        rate_is_right=rate is None,
        so="but 1A has only sales with tax.",
        may_have_all=invoice.is_small,
    )
    if rate:  # the tax is worked out once the rate is known
        amounts = [mark for mark in amounts if mark.name != "Tax missing"]
    if only_igst := _only_igst(invoice, row):
        amounts = [only_igst, *(m for m in amounts if m.name != "IGST with CGST or SGST")]
    return [mark for mark in (_hsn(invoice, row, context), rate, *bad_amounts, *amounts) if mark]


def _hsn(invoice: SheetInvoice, row: SheetRow, context: Context) -> Mark | None:
    finding = hsn_finding(row.hsn)
    if finding and not row.hsn:
        return missing_hsn(invoice, row, context.suggestions)
    return finding and Mark(finding.name, finding.line, "hsn")


def missing_hsn(invoice: SheetInvoice, row: SheetRow, suggestions: Suggestions) -> Mark:
    """What the client needs to answer: the item, or who bought it. With a suggestion if any."""
    pick = "Pick the right one, or type another"
    if row.hsn_options:
        why = several_in_register(row.items[0], row.hsn_options)
        return Mark(CHOOSE, pick, "hsn", why, options=tuple(map(Option, row.hsn_options)))
    why, line = _why_missing(invoice, row, suggestions)
    found = suggestions.find(invoice.gstin, row)
    if found is None:
        return Mark("HSN missing", line, "hsn", why)
    options = tuple(map(Option, found.hsns))
    if len(options) > 1:
        return Mark(CHOOSE, pick, "hsn", f"{why} {found.why}", options=options)
    [hsn] = found.hsns
    line = f"Click Use {hsn} if it's right. {found.why}"
    return Mark("HSN missing", line, "hsn", why, options=options, suggested=hsn)


def _why_missing(invoice: SheetInvoice, row: SheetRow, suggestions: Suggestions) -> tuple[str, str]:
    if row.items:
        group = f", in the stock group {' and '.join(row.groups)}" if row.groups else ""
        count = suggestions.rows_with(row.items[0])
        filled = f"It's filled on all {count} rows of this item" if count > 1 else "It's saved"
        return f"The register has no HSN for {row.items[0]}{group}.", f"Type it. {filled}"
    if invoice.is_small:
        at = f" at {write_rate(row.rate)}%" if row.rate is not None else ""
        why = f"GSTR-1 has only the total of these sales{at}, and the register has none of them."
        return why, "Type the HSN of what was sold"
    buyer = f" The buyer is {invoice.name or invoice.gstin}." if invoice.gstin else ""
    if invoice.is_note:
        note = invoice.document_type.lower()
        return f"GSTR-1 doesn't give the HSN of a {note}.{buyer}", "Type it from the note"
    why = f"GSTR-1 doesn't give the HSN, and this invoice isn't in the register.{buyer}"
    return why, "Type it from the bill"


def _rate(invoice: SheetInvoice, row: SheetRow) -> Mark | None:
    if row.rate is not None:
        return None
    if "rate" in row.unreadable:
        return Mark("Tax Rate invalid", NUMBERS_ONLY, "rate")
    if row.items and len(invoice.rates) > 1:
        rates = [write_rate(rate) for rate in invoice.rates]
        listed = " and ".join(f"{rate}%" for rate in rates)
        why = f"GSTR-1 has this invoice at {listed}. The register's amounts don't fit them."
        line = "Pick the rate of this row from the bill"
        return Mark("Rate unclear", line, "rate", why, options=tuple(map(Option, rates)))
    return Mark("Rate missing", FROM_BILL, "rate", "This row has no tax rate, and 1A needs it.")


def _only_igst(invoice: SheetInvoice, row: SheetRow) -> Mark | None:
    if invoice.supply_type != SupplyType.B2C_LARGE or not (row.cgst or row.sgst):
        return None
    why = "B2C-Large is a sale to another state, so it has only IGST."
    field = "cgst" if row.cgst else "sgst"
    return Mark("Only IGST on B2C-Large", "Clear CGST and SGST", field, why)
