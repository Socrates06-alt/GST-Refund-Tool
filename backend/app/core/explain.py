"""What each error or note in a sheet means, in full. It opens from the icon beside its name.

An error's line says what to do. This says what's wrong, so the two are read together.
"""

import re

from app.core.gstin import check_digit

EXPLANATIONS = {
    # --- Supplier and invoice ---
    "Supply type missing": (
        "1A needs to know if this purchase is under reverse charge. 2B doesn't say."
    ),
    "GSTIN missing": "This row has no GSTIN, so the tool can't tell which supplier it's for.",
    "GSTIN invalid": (
        "A GSTIN has 15 characters: 2 digits for the state, the 10 of the PAN, and 3 more."
    ),
    "Client's own GSTIN": (
        "This is the client's own GSTIN. A purchase needs the GSTIN of who sold it."
    ),
    "Name missing": "1A needs the supplier's name, and this cell is blank.",
    "Name too long": "1A takes a name of up to 100 characters. This one is longer.",
    "Document type missing": "2B doesn't say if this is an invoice, a credit note or a debit note.",
    "Number missing": "This invoice has no number, or only zeros and symbols.",
    "Number too long": "An invoice number can have up to 16 characters. This one is longer.",
    "Symbol in the number": "This number has a symbol or a space that GST doesn't allow.",
    "Date missing": "This invoice has no date. Its tax rate and financial year depend on it.",
    "Date invalid": "What's in this cell isn't a real date.",
    "Date before GST": "An invoice from before GST can't be in a GST refund.",
    "Date in the future": "This date hasn't come yet, so it can't be right.",
    "Date after the claim": "This invoice is dated after the last month of this claim.",
    "2B period invalid": (
        "1A needs the month of the 2B that has this invoice. This cell has no month."
    ),
    # --- HSN, rate and category ---
    "HSN missing": "This row has no HSN, so the tool can't tell what the item is.",
    "Choose the HSN": (
        "The register gives no usable HSN, and the tool can't tell which one this is."
    ),
    "HSN invalid": "An HSN has 4, 6 or 8 digits, and nothing else.",
    "Rate missing": (
        "There's no rate in the register, and the tool couldn't work it out from the tax."
    ),
    "CGST % and SGST % differ": (
        "Each is half of the total rate, so they must be equal in the register."
    ),
    "Unusual rate": (
        "GST has no such rate for this item on this date. The bill may have items at different "
        "rates, or a wrong amount."
    ),
    "Category missing": (
        "Every row needs a category, and there's none yet for this supplier and HSN."
    ),
    "Wrong category": (
        "An HSN that starts with 99 is a service, and any other is goods. The category here "
        "doesn't match the HSN."
    ),
    "Two categories": (
        "The master has this supplier and HSN twice, with different categories. The tool can't "
        "tell which one to use."
    ),
    "Inputs or Capital Goods?": "The register and the master don't agree on what this item is.",
    # --- Amounts ---
    "Value missing": "This row has no taxable value, so its tax can't be checked.",
    "Tax is more than value": (
        "Tax is a part of the value, so it can't be more. One of them is wrong."
    ),
    "Tax missing": "A row needs IGST, or both CGST and SGST. Without tax there's no ITC to claim.",
    "IGST with CGST or SGST": (
        "A sale between states has IGST. A sale within a state has CGST and SGST. One invoice "
        "can't have both."
    ),
    "CGST and SGST differ": "Each is half of the tax, so they must be equal.",
    "Tax doesn't match rate": "The taxable value at this rate gives a different tax.",
    "Cess missing": "2B has cess on this invoice, but no row here has it.",
    "Amount too long": "1A can't take an amount this long.",
    "Minus amount": "1A doesn't take minus amounts, even on a credit note.",
    "Total tax is wrong": "This must be IGST, CGST, SGST and cess added up.",
    # --- 17(5) and eligibility ---
    "17(5) not answered": (
        "Section 17(5) can block the ITC on this HSN. It depends on what the item was used for, "
        "so the tool can't answer it."
    ),
    "Eligible for ITC missing": "1A needs an answer here, and this cell is blank.",
    "ITC availability unclear": (
        "2B normally says if the ITC can be claimed. For this invoice it doesn't."
    ),
    "Eligible for ITC is wrong": "This answer must agree with 2B and with the 17(5) answer.",
    "Eligible ITC missing": (
        "Only a part of this ITC can be claimed, and the tool can't tell how much."
    ),
    "Eligible ITC too high": (
        "The ITC claimed can't be more than the tax that can be claimed on this row."
    ),
    # --- Against 2B and other invoices ---
    "Entered twice?": (
        "The register's amount is exactly twice the bill, so it may be entered twice there."
    ),
    "Doesn't add up to 2B": "The rows of an invoice must add up to its amounts in 2B.",
    "Not in 2B": "Only invoices in 2B can be claimed. 2B has none with this GSTIN and number.",
    "Same invoice twice": "Claiming the same invoice twice would double its ITC.",
    "Same note number": "A credit note and a debit note of this supplier have the same number.",
    "Duplicate row": "Rows of one invoice with the same HSN, rate and category must be one row.",
    # --- Notes ---
    "Close match": (
        "The number in the register is different, but it's the same supplier. The tool took it "
        "as the same invoice."
    ),
    "2B's rate used": (
        "The value agrees with 2B, but the register's tax doesn't. The tool used 2B's rate."
    ),
    "Changed from 2B": "This cell was typed over, so it's not what 2B has.",
    # --- 17(5) list ---
    "Answer missing": (
        "The tool needs to know if the ITC on this HSN is blocked under section 17(5)."
    ),
    "Already in the list": "Each HSN has one answer, and this one is already in another row.",
    # --- Earlier claims ---
    "Month missing": "A claim needs both its first and its last month.",
    "Months are reversed": "The From month is later than the To month.",
    "Before GST": "Nothing can be claimed for a month before GST.",
    "Future month": "Only a month that has already come can be claimed.",
    "Already claimed": "A month can be in only one claim, and one of these is in another.",
}
NOT_A_NUMBER = "This cell must have a number, such as 1500.00."


def explain(name: str, value: str = "") -> str:
    """`value` is what's in the cell, to say what's wrong with it. Blank if there's none to give."""
    if value and name == "GSTIN invalid":
        return _gstin(value)
    if value and name == "HSN invalid":
        return f"{EXPLANATIONS[name]} {_hsn(value)}"
    if name.startswith("Unusual rate"):
        return EXPLANATIONS["Unusual rate"]
    if found := EXPLANATIONS.get(name):
        return found
    return NOT_A_NUMBER if name.endswith(" invalid") else ""  # an amount, by its column's name


def _gstin(gstin: str) -> str:
    if len(gstin) != 15:
        return f"A GSTIN has 15 characters. This one has {len(gstin)}."
    if not re.fullmatch("[0-9A-Z]+", gstin):
        return "A GSTIN has only letters and digits. This one has something else."
    if not gstin[:2].isdigit():
        return f"A GSTIN starts with the 2 digits of the state. This one starts with {gstin[:2]}."
    if not re.fullmatch("[A-Z]{5}[0-9]{4}[A-Z]", gstin[2:12]):
        return (
            "Characters 3 to 12 are the PAN: 5 letters, 4 digits and a letter. "
            f"Here they are {gstin[2:12]}."
        )
    if check_digit(gstin[:14]) != gstin[14]:
        return (
            "The last character of a GSTIN is worked out from the other 14. "
            "Here it doesn't agree with them, so at least one character is mistyped."
        )
    return EXPLANATIONS["GSTIN invalid"]


def _hsn(hsn: str) -> str:
    if hsn.isdigit():
        return f"This one has {len(hsn)}."
    return f"This one is {hsn}."
