"""Makes a made-up GSTR-3B as the portal's PDF gives it: the same words, in the same order.

A small PDF is written by hand, as nothing else in the tool needs to make one.
"""

from collections.abc import Sequence

from app.core.dates import Month
from tests.samples.workbooks import CLIENT

MARCH = Month(2025, 3)
NONE = (0, 0, 0, 0)


def lines_of(
    sales=(0, *NONE), reverse_charge=(0, *NONE), reverse_charge_itc=NONE, other_itc=NONE,
    by_rules=NONE, others=NONE, *, month=MARCH, gstin=CLIENT, arn="AA320325000001A",
) -> list[str]:  # fmt: skip
    """Sales and reverse charge start with their taxable value. Then the taxes, in order."""
    name, year = str(month).split()
    first = int(year) - (month.month < 4)
    return [
        "Form GSTR-3B", "[See rule 61(5)]",
        f"Year {first}-{(first + 1) % 100:02d}", f"Period {name}",
        f"GSTIN of the supplier {gstin}",
        "2(a). Legal name of the registered person SAMPLE FOOTWEAR EXPORTS",
        f"2(c). ARN {arn}", "2(d). Date of ARN 21/04/2025",
        "(a) Outward taxable supplies (other than zero rated, nil rated and ", "exempted)",
        _write(sales),
        "(b) Outward taxable supplies (zero rated) 0.00 0.00 - - 0.00",
        "(c ) Other outward supplies (nil rated, exempted) 0.00 - - - -",
        f"(d) Inward supplies (liable to reverse charge) {_write(reverse_charge)}",
        "(e) Non-GST outward supplies 0.00 - - - -",
        "4. Eligible ITC", "A. ITC Available (whether in full or part)",
        "(1) Import of goods 0.00 0.00 0.00 0.00", "(2) Import of services 0.00 0.00 0.00 0.00",
        "(3) Inward supplies liable to reverse charge (other than 1 & 2 above) "
        + _write(reverse_charge_itc),
        "  FILED ",
        "(4) Inward supplies from ISD 0.00 0.00 0.00 0.00",
        f"(5) All other ITC {_write(other_itc)}",
        "B. ITC Reversed",
        f"(1) As per rules 38,42 & 43 of CGST Rules and section 17(5) {_write(by_rules)}",
        f"(2) Others {_write(others)}",
    ]  # fmt: skip


def gstr_3b(*args, **more) -> bytes:
    return to_pdf(lines_of(*args, **more))


def _write(amounts: Sequence[float]) -> str:
    return " ".join(f"{amount:.2f}" for amount in amounts)


def to_pdf(lines: Sequence[str]) -> bytes:
    shown = "".join(
        f"({line.replace('(', chr(92) + '(').replace(')', chr(92) + ')')}) Tj T*\n"
        for line in lines
    )
    text = f"BT /F1 9 Tf 12 TL 30 800 Td\n{shown}ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(text), text),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    made, places = b"%PDF-1.4\n", []
    for number, one in enumerate(objects, start=1):
        places.append(len(made))
        made += b"%d 0 obj\n%s\nendobj\n" % (number, one)
    start = len(made)
    made += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    made += b"".join(b"%010d 00000 n \n" % place for place in places)
    made += b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objects) + 1)
    return made + b"startxref\n%d\n%%%%EOF" % start
