"""The built-in lists must say the same as the rule files."""

import re
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.core.dates import read_date
from app.lists.blocked_credit import all_items
from app.lists.gst_rates import all_rates

DOCS = Path(__file__).parents[3]


def table(text: str, first_heading: str) -> list[list[str]]:
    """The rows of the table that has this first heading, without the heading itself."""
    lines = iter(text.splitlines())
    for line in lines:
        if line.startswith(f"| {first_heading} |"):
            break
    next(lines)
    rows = []
    for line in lines:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def read_end(text: str) -> date | None:
    return None if text == "Still in force" else read_date(text)


def read_codes(text: str) -> tuple[str, ...]:
    if text == "Any goods":
        return ("any goods",)
    return tuple(re.findall(r"[0-9]+", text))


def test_gst_rates():
    text = (DOCS / "GST_list.md").read_text(encoding="utf-8")
    main, special = text.split("## Special rates")
    main_rows = table(main.split("## Main rates")[1], "Rate")
    special_rows = table(special, "Rate")
    assert (len(main_rows), len(special_rows)) == (5, 10)

    wanted = [
        (Decimal(rate.rstrip("%")), read_date(start), read_end(end), ("any",))
        for rate, start, end in main_rows
    ] + [
        (Decimal(rate.rstrip("%")), read_date(start), read_end(end), read_codes(codes))
        for rate, start, end, _, codes in special_rows
    ]
    assert [(r.rate, r.start, r.end, r.codes) for r in all_rates()] == wanted


def test_blocked_credit():
    text = (DOCS / "17(5)_list.md").read_text(encoding="utf-8")
    wanted = [tuple(row) for row in table(text, "Prefix")]
    assert len(wanted) == 62
    assert [(i.code, i.item, i.clause, i.usually, i.allowed_when) for i in all_items()] == wanted
