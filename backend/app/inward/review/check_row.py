"""Checks the columns that each row has for itself.

An error that depends on another waits for it: only the first of the two is shown.
"""

from decimal import Decimal

from app.core.category import Category
from app.core.money import MAX_DIGITS, add_up, agree, check_amount, tax_at, write_amount, write_rate
from app.core.problems import Problem
from app.core.source import Source
from app.inward.eligibility import NO, expected_eligible
from app.inward.review.columns import AMOUNTS, COLUMNS
from app.inward.review.context import Context
from app.inward.review.marks import Choice, Mark
from app.inward.review.sheet import SheetInvoice, SheetRow
from app.lists.blocked_credit import BlockedAnswer
from app.lists.gst_rates import RateAnswer, judge_rate
from app.setup.wording import category_finding, hsn_finding

FROM_BILL = "Type it from the bill"
NUMBERS_ONLY = "Type numbers only"


def check_row(invoice: SheetInvoice, row: SheetRow, context: Context) -> list[Mark]:
    hsn, rate = _hsn(invoice, row, context), _rate(invoice, row)
    bad_amounts = _amounts(row)
    unclear = {mark.field for mark in bad_amounts}
    amounts = _value_and_taxes(row, unclear, rate_is_right=rate is None)
    # Without the tax there's no rate to find. On a split row it's the other way round
    if rate and row.rate is None and any(mark.name == "Tax missing" for mark in amounts):
        if len(invoice.rows) == 1:
            rate = None
        else:
            amounts = []
    found = [
        hsn,
        rate,
        None if hsn else _category(invoice, row, context),
        *bad_amounts,
        *amounts,
        _total(row, unclear),
        *([] if hsn else _eligibility(invoice, row, unclear)),
    ]
    return [mark for mark in found if mark]


def _hsn(invoice: SheetInvoice, row: SheetRow, context: Context) -> Mark | None:
    finding = hsn_finding(row.hsn)
    if finding is None:
        return None
    if row.hsn:
        return Mark(finding.name, finding.line, "hsn")
    known = context.master.hsns(invoice.gstin)
    if len(known) > 1:
        line = "Pick one. This supplier has several in the master"
        return Mark("Choose the HSN", line, "hsn", options=tuple(known))
    return Mark("HSN missing", FROM_BILL, "hsn", options=tuple(known))


def _rate(invoice: SheetInvoice, row: SheetRow) -> Mark | None:
    if "rate" in row.unreadable or (row.rate is not None and row.rate < 0):
        return Mark(f"{COLUMNS['rate']} invalid", NUMBERS_ONLY, "rate")
    if row.rate is None:
        rates_differ = invoice.match and not row.added and not row.is_typed("rate")
        if rates_differ and row.value and tax_of(row):  # otherwise it would have been calculated
            line = "Type the total rate from the bill"
            return Mark("CGST % and SGST % differ", line, "rate")
        return Mark("Rate missing", FROM_BILL, "rate")
    if row.is_typed("rate"):
        return None  # accepted if the tax agrees with it, which is checked with the taxes
    judged = judge_rate(row.rate, invoice.rate_date, row.hsn, is_note=invoice.two_b.is_note)
    if judged not in (RateAnswer.NOT_LISTED, RateAnswer.WRONG_HSN):
        return None
    name, line = (
        f"Unusual rate {write_rate(row.rate)}%",
        "Check the bill, as this isn't a normal GST rate",
    )
    mixed = len(invoice.rows) == 1 and row.sources.get("rate") == Source.CALCULATED
    choices = (Choice.ADD_ROW,) if mixed else ()
    return Mark(name, line, "rate", choices=choices, group="Unusual rate")


def _category(invoice: SheetInvoice, row: SheetRow, context: Context) -> Mark | None:
    in_master = context.master.category(invoice.gstin, row.hsn)
    if not row.category and row.fixed_asset and in_master == Category.INPUTS:
        line = "Pick one. Tally says Fixed Asset, but the master says Inputs"
        return Mark("Inputs or Capital Goods?", line, "category")
    finding = category_finding(row.category, row.hsn)
    return finding and Mark(finding.name, finding.line, finding.field)


def _amounts(row: SheetRow) -> list[Mark]:
    found = []
    for name in AMOUNTS:
        problem = check_amount(getattr(row, name))
        if name in row.unreadable:
            found.append(Mark(f"{COLUMNS[name]} invalid", NUMBERS_ONLY, name))
        elif problem is Problem.TOO_LONG:
            found.append(Mark("Amount too long", f"Use up to {MAX_DIGITS} digits", name))
        elif problem is Problem.MINUS:
            found.append(Mark("Minus amount", "Remove the minus sign", name))
    return found


def tax_of(row: SheetRow) -> Decimal:
    """Without cess."""
    return add_up(row.igst, row.cgst, row.sgst)


def _value_and_taxes(row: SheetRow, unclear: set[str], *, rate_is_right: bool) -> list[Mark]:
    if unclear & {"value", "igst", "cgst", "sgst"}:
        return []
    if row.value is None:
        return [Mark("Value missing", FROM_BILL, "value")]
    if row.igst and (row.cgst or row.sgst):
        return [Mark("IGST with CGST or SGST", "Keep IGST, or CGST and SGST", "igst")]
    line = "Type the tax, or leave the invoice out"
    if not tax_of(row):
        return [Mark("Tax missing", line, "igst")]
    if not row.igst and not (row.cgst and row.sgst):
        return [Mark("Tax missing", line, "sgst" if row.cgst else "cgst")]

    tax, found, first_tax = tax_of(row), [], "igst" if row.igst else "cgst"
    if tax > row.value:  # to the paisa, as in the utility
        found.append(Mark("Tax is more than value", "Correct them from the bill", "value"))
    if not agree(row.cgst or 0, row.sgst or 0):
        found.append(Mark("CGST and SGST differ", "Make both the same amount", "cgst"))
    elif rate_is_right and not agree(tax_at(row.value, row.rate), tax):
        at_rate = write_amount(tax_at(row.value, row.rate))
        line = f"At {write_rate(row.rate)}%, the tax should be {at_rate}, not {write_amount(tax)}"
        found.append(Mark("Tax doesn't match rate", line, first_tax))
    return found


def _total(row: SheetRow, unclear: set[str]) -> Mark | None:
    if unclear & {"igst", "cgst", "sgst", "cess", "total_tax"}:
        return None
    total = add_up(tax_of(row), row.cess)
    if add_up(row.total_tax) == total:
        return None
    return Mark("Total tax is wrong", f"It should be {write_amount(total)}", "total_tax")


def _eligibility(invoice: SheetInvoice, row: SheetRow, unclear: set[str]) -> list[Mark]:
    two_b, found = invoice.two_b, []
    if not row.blocked:
        found.append(Mark("17(5) not answered", "Pick whether this ITC is blocked", "blocked"))
    answer = BlockedAnswer(row.blocked) if row.blocked else None
    expected = expected_eligible(two_b, answer)
    if not row.eligible:
        if answer is None:
            return found  # it follows the answer
        if two_b.document.itc_available is None:
            line = "Pick Yes or No, as 2B doesn't say"
            return [*found, Mark("ITC availability unclear", line, "eligible")]
        return [*found, Mark("Eligible for ITC missing", "Pick Yes, No or Partially", "eligible")]
    if expected.answers and row.eligible not in expected.answers:
        line = f"Pick {expected.answers[0]}, as {expected.reason}"
        found.append(Mark("Eligible for ITC is wrong", line, "eligible"))

    if unclear & {"eligible_itc", "total_tax"}:
        return found
    if row.eligible_itc is None:
        found.append(
            Mark("Eligible ITC missing", "Type how much ITC can be claimed", "eligible_itc")
        )
    else:
        most = add_up(None if row.eligible == NO else row.total_tax)
        if row.eligible_itc > most:  # to the paisa, as in the utility
            line = f"Type {write_amount(most)} or less" if most else "Type 0, as it isn't eligible"
            found.append(Mark("Eligible ITC too high", line, "eligible_itc"))
    return found
