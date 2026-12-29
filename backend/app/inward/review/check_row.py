"""Checks the columns that each row has for itself.

An error that depends on another waits for it: only the first of the two is shown.
"""

from decimal import Decimal

from app.core.category import Category
from app.core.money import add_up, agree, check_amount, tax_at, write_amount, write_rate
from app.core.problems import Problem
from app.core.source import Source
from app.inward.eligibility import NO, PARTIALLY, expected_eligible
from app.inward.review.columns import AMOUNTS, COLUMNS
from app.inward.review.context import Context
from app.inward.review.marks import Choice, Mark, Option
from app.inward.review.sheet import SheetInvoice, SheetRow
from app.lists.blocked_credit import BlockedAnswer
from app.lists.gst_rates import RateAnswer, judge_rate
from app.setup.wording import BLOCKED_OR_NOT, category_finding, hsn_finding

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
    known = tuple(
        Option(hsn, context.master.category(invoice.gstin, hsn))
        for hsn in context.master.hsns(invoice.gstin)
    )
    if len(known) > 1:
        why = (
            "The tool couldn't get this item's HSN from the register. The master has "
            f"{len(known)} HSNs for this supplier, so it can't tell which one is right."
        )
        line = "Pick the one on the bill, or type another"
        return Mark("Choose the HSN", line, "hsn", why, options=known)
    why = "The tool looked for this item's HSN in the register and the master, and found none."
    return Mark("HSN missing", FROM_BILL, "hsn", "" if known else why, options=known)


def _rate(invoice: SheetInvoice, row: SheetRow) -> Mark | None:
    if "rate" in row.unreadable or (row.rate is not None and row.rate < 0):
        return Mark(f"{COLUMNS['rate']} invalid", NUMBERS_ONLY, "rate")
    if row.rate is None:
        rates_differ = invoice.match and not row.added and not row.is_typed("rate")
        if rates_differ and row.value and tax_of(row):  # otherwise it would have been calculated
            line = "Type the total of both from the bill, such as 18"
            return Mark("CGST % and SGST % differ", line, "rate")
        return Mark("Rate missing", FROM_BILL, "rate")
    if row.is_typed("rate"):
        return None  # accepted if the tax agrees with it, which is checked with the taxes
    judged = judge_rate(row.rate, invoice.rate_date, row.hsn, is_note=invoice.two_b.is_note)
    if judged not in (RateAnswer.NOT_LISTED, RateAnswer.WRONG_HSN):
        return None
    rate, only_row = write_rate(row.rate), len(invoice.rows) == 1
    calculated = row.sources.get("rate") == Source.CALCULATED
    if calculated:
        why = f"The tax on this {'invoice' if only_row else 'row'} is {rate}% of its value."
    else:
        why = f"This item is at {rate}%."
    if judged is RateAnswer.WRONG_HSN:
        why += " GST has that rate only for some HSNs, and this isn't one of them."
    else:
        why += " There was no such GST rate on the invoice's date."
    line, choices = "Check the bill, and type the rate on it", ()
    if only_row and calculated:
        why += " The bill may have items at different rates, or an amount in it may be wrong."
        line = (
            "Check the bill. If it has items at different rates, click Add row and enter each one. "
            "If it has only one rate, type it"
        )
        choices = (Choice.ADD_ROW,)
    name = f"Unusual rate {rate}%"
    return Mark(name, line, "rate", why, choices=choices, group="Unusual rate")


def _category(invoice: SheetInvoice, row: SheetRow, context: Context) -> Mark | None:
    in_master = context.master.category(invoice.gstin, row.hsn)
    if not row.category and row.fixed_asset and in_master == Category.INPUTS:
        return Mark("Inputs or Capital Goods?", "Pick the right one", "category")
    finding = category_finding(row.category, row.hsn)
    if finding is None:
        return None
    why = finding.why
    if not row.category:
        why = "The master has no category for this supplier and HSN yet, so the tool can't fill it."
    return Mark(finding.name, finding.line, finding.field, why)


def _amounts(row: SheetRow) -> list[Mark]:
    found = []
    for name in AMOUNTS:
        problem = check_amount(getattr(row, name))
        if name in row.unreadable:
            found.append(Mark(f"{COLUMNS[name]} invalid", NUMBERS_ONLY, name))
        elif problem is Problem.TOO_LONG:
            found.append(Mark("Amount too long", "Correct it from the bill", name))
        elif problem is Problem.MINUS:
            found.append(Mark("Minus amount", "Type it without the minus sign", name))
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
        return [Mark("IGST with CGST or SGST", "Remove the one that isn't on the bill", "igst")]
    line = "Type the tax from the bill, or leave the invoice out"
    if not tax_of(row):
        why = "This row has no IGST, CGST or SGST, so there's no ITC to claim on it."
        return [Mark("Tax missing", line, "igst", why)]
    if not row.igst and not (row.cgst and row.sgst):
        there, blank = ("CGST", "SGST") if row.cgst else ("SGST", "CGST")
        why = f"This row has {there} but no {blank}. A sale within a state has both."
        return [Mark("Tax missing", line, blank.lower(), why)]

    tax, found, first_tax = tax_of(row), [], "igst" if row.igst else "cgst"
    if tax > row.value:  # to the paisa, as in the utility
        value = write_amount(row.value)
        why = f"The tax is {write_amount(tax)}, which is more than the value, {value}."
        found.append(Mark("Tax is more than value", "Correct them from the bill", "value", why))
    if not agree(row.cgst or 0, row.sgst or 0):
        cgst, sgst = write_amount(row.cgst or 0), write_amount(row.sgst or 0)
        why = (
            f"CGST is {cgst} and SGST is {sgst}. Each is half of the tax, so they must be the same."
        )
        line = "Correct them from the bill, or leave the invoice out"
        found.append(Mark("CGST and SGST differ", line, "cgst", why))
    elif rate_is_right and not agree(tax_at(row.value, row.rate), tax):
        at_rate = write_amount(tax_at(row.value, row.rate))
        why = (
            f"At {write_rate(row.rate)}%, the tax on {write_amount(row.value)} should be "
            f"{at_rate}. This row has {write_amount(tax)}."
        )
        line = "Correct the rate, the value or the tax from the bill"
        found.append(Mark("Tax doesn't match rate", line, first_tax, why))
    return found


def _total(row: SheetRow, unclear: set[str]) -> Mark | None:
    if unclear & {"igst", "cgst", "sgst", "cess", "total_tax"}:
        return None
    total = add_up(tax_of(row), row.cess)
    if add_up(row.total_tax) == total:
        return None
    has = "is blank" if row.total_tax is None else f"has {write_amount(row.total_tax)}"
    why = f"IGST, CGST, SGST and cess on this row add up to {write_amount(total)}. This cell {has}."
    return Mark("Total tax is wrong", f"Type {write_amount(total)}", "total_tax", why)


def _eligibility(invoice: SheetInvoice, row: SheetRow, unclear: set[str]) -> list[Mark]:
    two_b, found = invoice.two_b, []
    if not row.blocked:
        found.append(Mark("17(5) not answered", BLOCKED_OR_NOT, "blocked"))
    answer = BlockedAnswer(row.blocked) if row.blocked else None
    expected = expected_eligible(two_b, answer)
    if not row.eligible:
        if answer is None:
            return found  # it follows the answer
        if two_b.document.itc_available is None:
            usual = expected.answers[0]
            line = f"Pick {usual} if this ITC can be claimed, or No if it can't"
            if usual == NO:
                line = f"Pick No, as {expected.reason}"
            return [*found, Mark("ITC availability unclear", line, "eligible")]
        return [*found, Mark("Eligible for ITC missing", "Pick Yes, No or Partially", "eligible")]
    if expected.answers and row.eligible not in expected.answers:
        why = f"Eligible for ITC is {row.eligible}, but {expected.reason}."
        line = f"Pick {expected.answers[0]}"
        found.append(Mark("Eligible for ITC is wrong", line, "eligible", why))

    if unclear & {"eligible_itc", "total_tax"}:
        return found
    if row.eligible_itc is None:
        why = "This cell is blank. It must have how much of this row's tax can be claimed."
        if row.eligible == PARTIALLY:
            why = (
                "Eligible for ITC is Partially, so only some of the tax of "
                f"{write_amount(row.total_tax or 0)} can be claimed. The tool can't tell how much."
            )
        line = "Type the amount that can be claimed"
        found.append(Mark("Eligible ITC missing", line, "eligible_itc", why))
    else:
        most = add_up(None if row.eligible == NO else row.total_tax)
        if row.eligible_itc > most:  # to the paisa, as in the utility
            has = write_amount(row.eligible_itc)
            why = f"This cell has {has}, but the tax on this row is only {write_amount(most)}."
            line = f"Type {write_amount(most)} or less"
            if row.eligible == NO:
                line = "Type 0"
                why = f"Eligible for ITC is No, so nothing can be claimed. This cell has {has}."
            found.append(Mark("Eligible ITC too high", line, "eligible_itc", why))
    return found
