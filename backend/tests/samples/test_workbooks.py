"""The made-up files must look like the real ones, or the tests that use them prove nothing."""

from openpyxl import load_workbook

from app.core.gstin import check_gstin
from tests.samples import workbooks as samples


def values(sheet, row):
    return [cell.value for cell in sheet[row]]


def test_suppliers_have_valid_gstins():
    suppliers = [samples.NORTHGATE, samples.BLUEFERN, samples.KESTREL, samples.HARBOUR]
    assert [check_gstin(gstin) for _, gstin in suppliers] == [None] * 4
    assert check_gstin(samples.CLIENT) is None


def test_2b_layout(tmp_path):
    samples.save_samples(tmp_path)
    book = load_workbook(tmp_path / f"032025_{samples.CLIENT}_GSTR2B.xlsx")
    b2b, notes = book["B2B"], book["B2B-CDNR"]

    # Heading positions seen in the real files
    assert [b2b[c].value for c in ("A5", "C6", "E6", "H5", "I5", "J6", "M6", "P5", "U5")] == [
        "GSTIN of supplier", "Invoice number", "Invoice Date", "Supply Attract Reverse Charge",
        "Taxable Value (₹)", "Integrated Tax(₹)", "Cess(₹)", "ITC Availability", "IRN Date",
    ]  # fmt: skip
    assert [notes[c].value for c in ("C6", "D6", "J5", "K6", "O5", "P6", "S6", "W5", "AB5")] == [
        "Note number", "Note type", "Taxable Value (₹)", "Integrated Tax(₹)",
        "Whether ITC to be reduced (Taxpayer's Input)", "Integrated Tax(₹)", "Cess(₹)",
        "ITC Availability", "IRN Date",
    ]  # fmt: skip
    assert {"A1:U3", "A5:A6", "C5:F5", "J5:M5"} <= {str(m) for m in b2b.merged_cells.ranges}
    assert {"A1:AB3", "C5:G5", "P5:S5"} <= {str(m) for m in notes.merged_cells.ranges}

    assert len(values(b2b, 7)) == b2b.max_column == 21
    assert notes.max_column == 28
    assert (b2b["C7"].value, b2b["E7"].value, b2b["I7"].value) == ("NS/2207", "04/03/2025", 48200)
    assert (notes["C7"].value, notes["J7"].value) == ("BP/CN/4", 1500)


def test_2b_without_read_me():
    assert "Read me" in samples.gstr_2b().sheetnames
    assert "Read me" not in samples.gstr_2b(period=None).sheetnames


def test_register_layouts():
    items = samples.march().items
    full, short = samples.register(items).active, samples.register(items, short=True).active
    assert (full.max_column, short.max_column) == (24, 21)
    assert "KFC Amt" in values(full, 2)
    assert "KFC Amt" not in values(short, 2)
    assert "Grand Total" in values(full, full.max_row)
    amount = values(full, 2).index("Amount")
    assert values(full, full.max_row)[amount] == sum(item.amount for item in items)
