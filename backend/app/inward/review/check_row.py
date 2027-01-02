"""Checks the columns that each row has for itself.

An error that depends on another waits for it: only the first of the two is shown.
"""

from app.core.category import Category
from app.core.money import add_up, write_amount, write_rate
from app.core.source import Source
from app.inward.eligibility import NO, PARTIALLY, expected_eligible
from app.inward.review.columns import AMOUNTS, COLUMNS
from app.inward.review.context import Context
from app.inward.review.sheet import SheetInvoice, SheetRow
from app.inward.review.split import is_not_in_register, rates_to_split
from app.lists.blocked_credit import BlockedAnswer
from app.lists.gst_rates import RateAnswer, judge_rate
from app.review.check_amounts import (
    FROM_BILL,
    NUMBERS_ONLY,
    check_amounts,
    check_value_and_taxes,
    tax_of,
)
from app.review.marks import Choice, Mark, Option
from app.setup.wording import BLOCKED_OR_NOT, category_finding, hsn_finding


def check_row(invoice: SheetInvoice, row: SheetRow, context: Context) -> list[Mark]:
    hsn, rate = _hsn(invoice, row, context), _rate(invoice, row)
    bad_amounts = check_amounts(row, AMOUNTS, COLUMNS)
    unclear = {mark.field for mark in bad_amounts}
    amounts = check_value_and_taxes(
        row, unclear, rate_is_right=rate is None, so="so there's no ITC to claim on it."
    )
    # Without the tax there's no rate to find. On a split row it's the other way round
    if rate and row.rate is None and any(mark.name == "Tax missing" for mark in amounts):
        if len(invoice.rows) == 1:
            rate = None
        else:
            amounts = []
    amounts = [_under_reverse_charge(invoice, row) or mark if mark.name == "Tax missing" else mark
               for mark in amounts]  # fmt: skip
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


def _under_reverse_charge(invoice: SheetInvoice, row: SheetRow) -> Mark | None:
    """The bill has no tax to type, as the buyer pays it."""
    two_b = invoice.two_b
    if tax_of(row) or two_b.amounts.tax or not two_b.document.reverse_charge:
        return None
    why = (
        "This invoice is under reverse charge, and 2B has no tax on it, so there's no ITC to claim."
    )
    return Mark("Tax missing", "Leave the invoice out", "igst", why)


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
    if known:
        why = (
            "The tool couldn't get this item's HSN from the register. The master has only "
            f"{known[0].value} for this supplier, and it may be for another item."
        )
        line = f"If the bill has {known[0].value}, click it. If not, type the one on the bill"
        return Mark("HSN missing", line, "hsn", why, options=known)
    why = "The tool looked for this item's HSN in the register and the master, and found none."
    return Mark("HSN missing", FROM_BILL, "hsn", why)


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
        if only_row and is_not_in_register(invoice):
            why = (
                "This invoice isn't in the purchase register, so the tool has only 2B's total. "
                f"The tax is {rate}% of its value."
            )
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
        if rates_to_split(invoice):
            line = (
                "Check the bill. If it has two rates and the same total as 2B, click Split by "
                "rates. If it has more, click Add row and enter each one. If it has only one "
                "rate, type it"
            )
            choices = (Choice.SPLIT, Choice.ADD_ROW)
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
