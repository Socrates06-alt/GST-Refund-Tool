"""The utility's own checks of both sides, and how it writes the JSON.

Written from the utility's code and not from our rules, so it can catch our own mistakes. Nothing
here uses anything of the tool. An inward row is a list of its 21 columns as text, from Sr. No.,
and an outward row of its 12.
"""

import json
import re
from datetime import date

GSTIN = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}[Z1-9A-J]{1}[0-9A-Z]{1}$"
INVOICE = r"^[a-zA-Z0-9/-]{0,16}$"
AMOUNT = r"^[0-9]{0,15}[.]{0,1}[0-9]{0,2}$"
DATE = r"^[0-3][0-9]-[0-1][0-9]-[0-9]{4}$"
IMPORTS = ("Import of Goods", "Import of Goods (Supplies from SEZ to DTA)")
REVERSAL = r"^-?[0-9]{1,15}(\.[0-9]{1,2})?$"


def rows_of(statement):
    """The rows of the sheet that would give this JSON."""
    rows = []
    for one in statement["stmt01A"]:
        for r in one.get("hsn", ()):
            taxes = [str(r[name]) if r[name] else "" for name in ("iamt", "camt", "samt", "cess")]
            rows.append([
                one["sno"], one["istype"], one["stin"], one["supNm"], one["idtype"], one["inum"],
                one.get("portcd", ""), one["idt"], r["hnum"], str(r["txRt"]), r["catgry"],
                str(r["txVal"]), *taxes, str(r["ttaxpd"]), r["itcavl"], r["itcelg"],
                str(r["itcamt"]), one["rtnprd2B"],
            ])  # fmt: skip
    return rows


def errors(statement, today):
    """What the utility would write beside each row. Empty if it would accept the sheet."""
    top = _heading(statement, today)
    rows, outward = rows_of(statement), outward_rows_of(statement)
    found = [_row(row, statement["gstin"], statement["toFp"], today) for row in rows]
    found += [_outward_row(row, statement["toFp"], today) for row in outward]
    found += [*_across(rows), *_across_outward(outward)]
    return [error for error in [*top, *found] if error]


def _heading(s, today):
    found = [] if re.match(GSTIN, s["gstin"]) else ["GSTIN is not available/incorrect"]
    dates = []
    for name in ("fromFp", "toFp"):
        if not re.match(r"^[0-1][0-9][0-9]{4}$", s[name]):
            return [f"{name} is invalid"]
        month, year = int(s[name][:2]), int(s[name][2:])
        if not 1 <= month <= 12 or not date(2017, 7, 1) <= date(year, month, 1) <= today:
            return [f"{name} is invalid"]
        dates.append(date(year, month, 1))
    if dates[1] < dates[0]:
        found.append("To Return period cannot be less than From Return period")
    for amounts in s["rvslData"].values():
        if not all(re.match(REVERSAL, amount) for amount in amounts.values()):
            found.append("Please enter the amount of reversals reported in GSTR-3B")
    return found


def _row(row, client, last, today):
    (_, supply, gstin, name, kind, number, port, on, hsn, rate, category, value,
     igst, cgst, sgst, cess, total, blocked, eligible, itc, period) = row  # fmt: skip
    if not supply:
        return "Please select Type of Inward Supply"
    if not gstin or gstin == client or not re.match(GSTIN, gstin):
        return "GSTIN of Supplier is not available/incorrect"
    if not name.strip() or len(name) > 100 or '"' in name or "/" in name:
        return "Supplier name"
    if not kind:
        return "Please Select Type of Document"
    if not number or not re.match(INVOICE, number) or not number.strip("0/"):
        return "Invoice No"
    if supply in IMPORTS and not re.match(r"^[a-zA-Z0-9]{6}$", port):
        return "Please Enter valid Port Code"
    if error := _wrong_date(on, last, today):
        return error
    if not hsn.isdigit() or len(hsn) not in (4, 6, 8):
        return "Invalid HSN/SAC"
    if not re.match(r"^[0-9]{1,2}(\.[0-9]{1,2})?$", rate):
        return "Tax rate"
    if not category:
        return "Please select Category of Inward Supplies"
    for amount in (value, igst, cgst, sgst, cess):
        if amount and (not re.match(AMOUNT, amount) or amount.endswith(".")):
            return "Amount"
    if not value:
        return "Invoice Value is mandatory"
    if (igst and (cgst or sgst)) or (not igst and not (cgst and sgst)):
        return "Please enter either Integrated tax or (Central and State) tax value"
    paid = sum(float(amount or 0) for amount in (igst, cgst, sgst, cess))
    if not total or round(float(total), 2) != round(paid, 2):
        return "Total Tax Paid must be equal to the sum"
    if not blocked:
        return "Please select Whether ITC blocked under Section 17(5) or not"
    if not eligible:
        return "Please select Eligible ITC"
    if eligible.upper() in ("YES", "PARTIALLY"):
        if not itc or not re.match(AMOUNT, itc):
            return "Amount of Eligible ITC"
        if float(itc) > float(total):
            return "Eligible ITC cannot exceed the Total Tax and Cess Paid"
    if period != "NA" and not re.match(r"^(0[1-9]|1[0-2])-[0-9]{4}$", period):
        return "GSTR-2B Return Period"
    return ""


def _wrong_date(on, last, today):
    if not re.match(DATE, on):
        return "Invoice date format"
    day, month, year = (int(part) for part in on.split("-"))
    try:
        when = date(year, month, day)
    except ValueError:
        return "Please enter valid date"
    if when > today or when < date(2017, 7, 1):
        return "Invoice date"
    if (year, month) > (int(last[2:]), int(last[:2])):
        return "Invoice Date cannot be greater than To Return period"
    return ""


def outward_rows_of(statement):
    rows = []
    for one in statement["stmt01A"]:
        for r in one.get("ohsn", ()):
            taxes = [str(r[name]) if r[name] else "" for name in ("iamt", "camt", "samt", "cess")]
            rows.append([
                one["sno"], one["ostype"], one["odtype"], one["oinum"], one["oidt"], r["hnum"],
                str(r["txVal"]), str(r["txRt"]), *taxes,
            ])  # fmt: skip
    return rows


def _outward_row(row, last, today):
    _, supply, kind, number, on, hsn, value, rate, igst, cgst, sgst, cess = row
    small = supply.upper() == "B2C-SMALL"
    if supply not in ("B2B", "B2C-Small", "B2C-Large"):
        return "Please select Type of Outward Supply"
    if kind not in ("Invoice/Bill of Entry", "Credit Note", "Debit Note"):
        return "Please Select Type of Document"
    if not number or not re.match(INVOICE, number) or number in ("0", "/0"):
        return "Invoice No"
    if error := _wrong_date(on, last, today):
        return error
    if not hsn.isdigit() or len(hsn) not in (4, 6, 8):
        return "Invalid HSN/SAC"
    if not re.match(r"^[0-9]{1,2}(\.[0-9]{1,2})?$", rate):
        return "Please Enter a tax rate"
    if not value:
        return "Invoice Value of outward supplies is mandatory"
    for amount in (value, igst, cgst, sgst, cess):
        if amount and (not re.match(AMOUNT, amount) or amount.endswith(".")):
            return "Amount"
    if not small and ((igst and (cgst or sgst)) or (not igst and not (cgst and sgst))):
        return "Please enter either Integrated tax or (Central and State) tax value"
    if float(igst or 0) > float(value):
        return "Integrated tax cannot be greater than the value"
    if round(float(cgst or 0) + float(sgst or 0), 2) > float(value):
        return "Central and State tax cannot be greater than the value"
    return ""


def _across_outward(rows):
    found, same, notes, seen = [], {}, {}, set()
    for row in rows:
        _, supply, kind, number, on, hsn, _, rate, *_ = row
        year = int(on[6:]) - (int(on[3:5]) < 4)
        document = (kind, number, year)
        if same.setdefault(document, (on, supply)) != (on, supply):
            found.append("Should be same across all line items of the document")
        if kind != "Invoice/Bill of Entry" and notes.setdefault((number, year), kind) != kind:
            found.append("Outward Invoice with Duplicate Entry")
        if (key := (*document, hsn, rate)) in seen:
            found.append("Outward Invoice with Duplicate Entry")
        seen.add(key)
    return found


def _across(rows):
    found, same, notes, seen = [], {}, {}, set()
    for row in rows:
        _, supply, gstin, name, kind, number, port, on, hsn, rate, category, *_, period = row
        year = int(on[6:]) - (int(on[3:5]) < 4)
        invoice = (gstin, kind, number, year)
        details = (on, supply, name, port if supply in IMPORTS else "", period)
        if same.setdefault(invoice, details) != details:
            found.append("Should be same across all line items of the document")
        if kind != "Invoice/Bill of Entry" and notes.setdefault(
            (gstin, number, year), kind
        ) != kind:  # fmt: skip
            found.append("Inward Invoice with Duplicate Entry")
        if (key := (*invoice, hsn, rate, category.upper())) in seen:
            found.append("Inward Invoice with Duplicate Entry")
        seen.add(key)
    return found


def written_by_utility(statement):
    """The file's text, put together the way the utility does it, piece by piece."""
    s = statement
    text = f'{{"gstin":"{s["gstin"]}","fromFp":"{s["fromFp"]}","toFp":"{s["toFp"]}"'
    text += ',"refundRsn":"INVITC","version":"3.0","rvslData":{'
    text += ",".join(
        f'"{group}":{{'
        + ",".join(f'"{h}":"{s["rvslData"][group][h]}"' for h in ("tolIGST", "tolCGST",
                                                                  "tolSGST", "tolCess"))
        + "}"
        for group in ("rvslCGST", "rvslOthr")
    )  # fmt: skip
    text += '},"stmt01A":['
    invoices = {}
    for r in rows_of(s):
        key = (r[2].upper(), r[4].upper(), r[5].upper(), r[7])
        if key not in invoices:
            port = f',"portcd":"{r[6]}"' if r[6] else ""
            invoices[key] = (
                f'"istype":"{r[1]}","stin":"{r[2]}","supNm":"{r[3]}","idtype":"{r[4]}"'
                f',"inum":"{r[5]}"{port},"idt":"{r[7]}","rtnprd2B":"{r[20]}","hsn":[',
                [],
            )
        invoices[key][1].append(
            f'{{"hnum":"{r[8]}","txRt":{r[9]},"txVal":{r[11]},"iamt":{r[12] or 0}'
            f',"camt":{r[13] or 0},"samt":{r[14] or 0},"cess":{r[15] or 0},"ttaxpd":{r[16]}'
            f',"catgry":"{r[10]}","itcavl":"{r[17]}","itcelg":"{r[18]}","itcamt":{r[19]}}}'
        )
    outward = {}
    for r in outward_rows_of(s):
        key = (r[2].upper(), r[3].upper(), r[4])
        start = f'"ostype":"{r[1]}","odtype":"{r[2]}","oinum":"{r[3]}","oidt":"{r[4]}","ohsn":['
        outward.setdefault(key, (start, []))[1].append(
            f'{{"hnum":"{r[5]}","txRt":{r[7]},"txVal":{r[6]},"iamt":{r[8] or 0}'
            f',"samt":{r[10] or 0},"camt":{r[9] or 0},"cess":{r[11] or 0}}}'
        )
    text += ",".join(
        f'{{"sno":"{number}",{start}{",".join(rows)}]}}'
        for number, (start, rows) in enumerate([*invoices.values(), *outward.values()], start=1)
    )
    return text + "]}"


def read(content):
    return json.loads(content)
