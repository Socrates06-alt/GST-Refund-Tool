"""What each error or note in a sheet means, in full. It opens from the icon beside its name.

An error's line says what to do. This says what's wrong, so the two are read together. The errors
with figures of their own, such as two amounts that differ, say it themselves in `Finding.why`.
"""

import re

from app.core.gstin import check_digit

EXPLANATIONS = {
    # --- Supplier and invoice ---
    "Supply type missing": (
        "2B doesn't say if this purchase is under reverse charge, where the buyer pays the GST."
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
    "Date invalid": "What's typed here isn't a real date.",
    "Date before GST": (
        "GST began on 01-07-2017, so an invoice from before that can't be in a GST refund."
    ),
    "Date in the future": "This date hasn't come yet, so it can't be right.",
    "2B period invalid": (
        "1A needs the month of the 2B this invoice came in. This cell is blank, or isn't a month."
    ),
    # --- HSN, rate and category ---
    "HSN missing": "This row has no HSN, so the tool can't tell what the item is.",
    "HSN invalid": "An HSN has 4, 6 or 8 digits, and nothing else.",
    "Rate missing": (
        "The tool couldn't get a rate for this item from the register, or work it out from the tax."
    ),
    "CGST % and SGST % differ": (
        "In the register, this item's CGST % and SGST % are different. They must be the same, "
        "such as 9% and 9%."
    ),
    "Category missing": (
        "Every item needs one of three categories: Inputs, Input Services or Capital Goods. "
        "This cell has none of them."
    ),
    "Two categories": (
        "This supplier and HSN are in the master more than once, with different categories. The "
        "tool can't tell which one to use."
    ),
    "Inputs or Capital Goods?": (
        "The register has this item under Fixed Asset, which means Capital Goods. The master "
        "has it as Inputs."
    ),
    # --- Amounts ---
    "Value missing": "This row has no taxable value. Without it, the tax can't be checked.",
    "IGST with CGST or SGST": (
        "This row has IGST along with CGST or SGST. A sale between states has only IGST, and a "
        "sale within a state has only CGST and SGST."
    ),
    "Amount too long": "1A takes amounts of up to 15 digits. This one is longer.",
    "Minus amount": "1A doesn't take minus amounts, even on a credit note.",
    # --- 17(5) and eligibility ---
    "17(5) not answered": (
        "Under section 17(5), ITC can't be claimed on some purchases, such as cars, food and "
        "things for personal use. This HSN may be one of them."
    ),
    "Eligible for ITC missing": (
        "1A needs to know if this ITC can be claimed, and this cell is blank."
    ),
    "ITC availability unclear": (
        "2B has a column, ITC Availability, that says Yes or No. For this invoice it says neither."
    ),
    # --- Against 2B ---
    "Not in 2B": (
        "Only invoices in 2B can be claimed. The 2B uploaded for this claim has none with this "
        "GSTIN and number."
    ),
    # --- 17(5) list ---
    "Answer missing": (
        "Under section 17(5), ITC can't be claimed on some purchases, such as cars, food and "
        "things for personal use. The tool needs to know if this HSN is one of them."
    ),
    "Already in the list": "Each HSN has one answer, and this one is already in another row.",
    # --- Earlier claims ---
    "Month missing": "A claim needs both its first and its last month.",
    "Months are reversed": "The From month is later than the To month.",
    "Before GST": "Nothing can be claimed for a month before GST.",
    "Future month": "Only a month that has already come can be claimed.",
}
NOT_A_NUMBER = "This cell must have a number, such as 1500.00."


def explain(name: str, value: str = "") -> str:
    """`value` is what's in the cell, to say what's wrong with it. Blank if there's none to give."""
    if value and name == "GSTIN invalid":
        return _gstin(value)
    if value and name == "HSN invalid":
        return f"{EXPLANATIONS[name]} {_hsn(value)}"
    if value and name in ("Name too long", "Number too long"):
        return EXPLANATIONS[name].replace("is longer", f"has {len(value)}")
    if value and name == "Symbol in the number":
        found = dict.fromkeys(re.findall("[^A-Za-z0-9/-]", value))
        symbols = " and ".join("a space" if one.isspace() else one for one in found)
        return (
            f"This number has {symbols} in it, which GST doesn't allow."
            if found
            else EXPLANATIONS[name]
        )
    if found := EXPLANATIONS.get(name):
        return found
    if name == "Tax Rate invalid":
        return "This cell must have a rate, such as 18."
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
