from dataclasses import replace
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import DBAPIError

from app.core.dates import Month
from app.core.file_kind import FileKind
from app.core.finding import Refused
from app.setup.claims import (
    NotAllowed,
    mark_exported,
    remove_claim,
    save_earlier_claim,
    start_claim,
)
from app.setup.upload import (
    add_file,
    check_claim_files,
    list_files,
    open_files,
    pick_months,
    remove_file,
    set_ticks,
    where_shown,
)
from app.setup.uploaded_rows import list_register_items, list_sales
from app.storage.records import NotFound
from app.storage.tables import (
    Claim,
    Gstr1Document,
    Gstr1Small,
    RegisterItem,
    TwoBDocument,
)
from tests.samples import sales as samples_of_sales
from tests.samples import workbooks as samples
from tests.setup.common import TODAY

MARCH = samples.march()
SALES = samples_of_sales.march()
NAME = f"032025_{samples.CLIENT}_GSTR2B.xlsx"


@pytest.fixture
def claim(session, client):
    return start_claim(session, client)


@pytest.fixture
def add(session, store, client, claim):
    def add(book, name=NAME, **place):
        content = book if isinstance(book, bytes) else samples.to_bytes(book)
        args = (session, store, client, claim.id, name, content)
        return add_file(*args, **place, today=TODAY)

    return add


def gstr_1(*sales, **more):
    return samples_of_sales.to_json(samples_of_sales.gstr_1(sales, **more))


def two_b(invoices=MARCH.invoices, notes=MARCH.notes, **more):
    return samples.gstr_2b(invoices, notes, **more)


def total(session, table):
    return session.scalar(select(func.sum(table.value)))


def test_a_full_upload(session, client, claim, add):
    file = add(two_b())
    add(samples.register(MARCH.items), "register.xlsx")
    assert (file.month, file.gstin) == (Month(2025, 3), samples.CLIENT)
    assert total(session, TwoBDocument) == D("92700.00")
    assert total(session, RegisterItem) == D("83200.00")

    check = check_claim_files(session, client, claim)
    assert [finding.name for finding in check.ticks.values()] == [
        "Final 2B not ticked",
        "Client not ticked",
    ]
    set_ticks(session, client, claim.id, final_2b=True, register=True)
    check = check_claim_files(session, client, claim)
    assert [finding.name for finding in check.findings] == ["GSTR-1 missing"]
    add(gstr_1())
    assert check_claim_files(session, client, claim).ready


def names(session, client, claim):
    check = check_claim_files(session, client, claim, today=TODAY)
    return [finding.name for finding in check.files.values()]


def test_an_unreadable_file_is_kept_with_its_error(session, client, claim, add):
    file = add(b"not excel", place=FileKind.TWO_B)
    add(samples.register(MARCH.items))
    assert check_claim_files(session, client, claim).files[file.id].name == "Can't read"


def month_2b(name, year="2024-25", **more):
    number = f"{name[:3].upper()}/1"
    first = replace(MARCH.invoices[0], number=number, date="01/12/2024")
    return two_b([first], [], period=(name, year), **more)


def test_the_months_follow_the_files(session, store, client, claim, add):
    april = add(month_2b("April", "2025-26"))
    assert claim.title == "April 2025"
    add(month_2b("February"))
    assert claim.title == "February 2025 to April 2025"
    check = check_claim_files(session, client, claim, today=TODAY)
    assert [f.line for (kind, _), f in check.missing.items() if kind is FileKind.TWO_B] == [
        "Upload the 2B of March 2025"
    ]
    remove_file(session, store, client, claim.id, april.id, today=TODAY)
    assert claim.title == "February 2025"
    add(month_2b("April", "2025-26", gstin=samples.OTHER_CLIENT))
    add(month_2b("July", "2025-26"))
    assert claim.title == "February 2025"
    assert names(session, client, claim) == ["Another GSTIN", "Future month"]


def test_a_month_let_go_by_another_claim_is_taken_in(session, store, client, claim, add):
    earlier = save_earlier_claim(session, client, Month(2025, 2), Month(2025, 3), today=TODAY)
    add(two_b())
    add(month_2b("January"))
    assert claim.months == []
    assert names(session, client, claim) == ["Already claimed", "Too early"]
    remove_claim(session, store, client, earlier.id, earlier.version)
    claim.needs_filling = False
    open_files(session, client, claim.id, today=TODAY)
    assert (claim.title, claim.needs_filling) == ("January 2025 to March 2025", True)


def test_picked_months_stay(session, store, client, claim, add):
    february, march = Month(2025, 2), Month(2025, 3)
    pick_months(session, client, claim.id, february, march, today=TODAY)
    file = add(two_b())
    add(month_2b("April", "2025-26"))
    assert claim.title == "February 2025 to March 2025"
    assert names(session, client, claim) == ["Other month"]
    remove_file(session, store, client, claim.id, file.id, today=TODAY)
    assert claim.title == "February 2025 to March 2025"
    claim.months[1].due_date = date(2025, 5, 2)
    pick_months(session, client, claim.id, march, Month(2025, 4), today=TODAY)
    assert claim.months[0].due_date == date(2025, 5, 2)
    assert names(session, client, claim) == []


def test_a_month_stays_in_its_claim(session, client, claim, add):
    """Filing a later month first doesn't take this one away."""
    add(two_b())
    save_earlier_claim(session, client, Month(2025, 4), Month(2025, 4), today=TODAY)
    assert names(session, client, claim) == []
    add(month_2b("February"))
    assert (claim.title, names(session, client, claim)) == ("March 2025", ["Too early"])


def test_neither_a_2b_nor_a_register(session, client, claim, add):
    file = add(samples.master(MARCH.master_rows), place=FileKind.REGISTER)
    assert file.kind is None
    assert names(session, client, claim) == ["Wrong file"]


def test_a_file_that_goes_nowhere_is_refused(claim, session, add):
    """Neither the file nor the client says where it goes, so there's no place for its error."""
    with pytest.raises(Refused, match="not added: Upload an Excel file"):
        add(b"not excel", "scan.xlsx")
    with pytest.raises(Refused, match="Upload the 2B as downloaded from the portal"):
        add(samples.gstr_2b(period=None), "a.xlsx")  # a 2B, but of no month
    assert list_files(session, claim) == []


def test_an_error_is_shown_where_the_file_was_uploaded(session, client, claim, add):
    march, april = Month(2025, 3), Month(2025, 4)
    pick_months(session, client, claim.id, march, march, today=TODAY)

    def shown(book, *place):
        file = add(book, **dict(zip(("place", "place_month"), place, strict=False)))
        wrong = file.id in check_claim_files(session, client, claim, today=TODAY).files
        return wrong, where_shown(file, [march], wrong=wrong)

    of_april = month_2b("April", "2025-26")
    two_b_, sales = FileKind.TWO_B, FileKind.SALES
    assert shown(b"not excel", two_b_, march) == (True, (two_b_, march))
    assert shown(of_april, two_b_, march) == (True, (two_b_, march))
    assert shown(of_april, FileKind.GSTR_1, march) == (True, (FileKind.GSTR_1, march))
    assert shown(of_april) == (True, (two_b_, april))  # its own month, as no place was picked
    assert shown(of_april, two_b_) == (True, (two_b_, None))
    assert shown(b"not excel", sales) == (True, (sales, None))
    # Once it's right, it goes where it belongs
    assert shown(two_b(), FileKind.GSTR_1, april) == (False, (two_b_, march))


def test_a_february_invoice_in_march_is_fine_but_april_is_not(session, client, claim, add):
    add(two_b())  # the freight invoice is dated 20 February
    assert names(session, client, claim) == []
    late = replace(MARCH.invoices[0], number="NS/9", date="05/04/2025")
    add(two_b([late], []))
    assert names(session, client, claim) == ["Wrong month"]


def test_the_same_files_again(session, client, claim, add):
    for _ in range(2):
        add(two_b())
        add(samples.register(MARCH.items), "another name.xlsx")
    assert names(session, client, claim) == ["Uploaded twice", "Uploaded twice"]


def test_removing_a_file_removes_its_rows(session, store, client, claim, add):
    file = add(two_b())
    remove_file(session, store, client, claim.id, file.id)
    assert list_files(session, claim) == []
    assert total(session, TwoBDocument) is None


def test_removing_a_claim_removes_everything_in_it(session, store, client, claim, add):
    add(two_b())
    remove_claim(session, store, client, claim.id, claim.version)
    assert total(session, TwoBDocument) is None


def test_an_exported_claim_is_locked(session, store, client, claim, add):
    file = add(two_b())
    mark_exported(session, client, claim.id, claim.version)
    with pytest.raises(NotAllowed):
        add(two_b())
    with pytest.raises(NotAllowed):
        remove_file(session, store, client, claim.id, file.id)
    with pytest.raises(NotAllowed):
        set_ticks(session, client, claim.id, final_2b=True, register=True)


def test_a_file_of_another_claim_cannot_be_removed(session, store, client, other_client, add):
    file = add(two_b())
    theirs = start_claim(session, other_client)
    with pytest.raises(NotFound):
        remove_file(session, store, other_client, theirs.id, file.id)


@pytest.mark.parametrize("table", [TwoBDocument, RegisterItem, Gstr1Document])
def test_rows_as_read_can_never_be_changed(session, add, table):
    add(two_b())
    add(gstr_1(*SALES))
    add(samples.register(MARCH.items))
    with pytest.raises(DBAPIError, match="never changed"):
        session.execute(update(table).values(number="changed"))


def test_what_was_not_used_is_kept_for_the_summary(add):
    book = two_b()
    book["B2B"]["J8"] = "abc"
    samples.add_amendments(book, [("NS/2100", "05/02/2025", samples.NORTHGATE)])
    file = add(book)
    assert file.other_sheets == {"B2BA": 1}
    assert file.amendments[0]["date"] == "2025-02-05"
    assert file.unread[0]["text"] == "abc"


# --- Outward ------------------------------------------------------------------------------


def test_a_gstr_1(session, add):
    note = replace(SALES[1], number="CN/1", kind="C")
    totals = [samples_of_sales.small(5000, 12)]
    others = samples_of_sales.other_tables()
    file = add(gstr_1(*SALES, note, totals=totals, **others), "x.json")
    assert (file.kind, file.month, file.gstin) == (
        FileKind.GSTR_1, Month(2025, 3), samples.CLIENT)  # fmt: skip
    assert {one["name"]: one["value"] for one in file.other_tables}["Exports"] == "1000.00"
    assert {one["section"] for one in file.amendments} == {"b2ba", "cdnra"}
    found = list_sales(session, session.get(Claim, file.claim_id))
    assert [(d.number, [(one.rate, one.value) for one in lines]) for d, lines in found] == [
        ("SF/101", [(12, 3000), (18, 1500)]), ("SF/102", [(12, 5000)]), ("SF/103", [(12, 2000)]),
        ("CN/1", [(12, 5000)])]  # fmt: skip
    assert total(session, Gstr1Small) == 5000


def test_a_gstr_1_uploaded_twice(session, client, claim, add):
    totals = [samples_of_sales.small(5000, 12)]
    for _ in range(2):
        add(gstr_1(*SALES))
    assert names(session, client, claim) == ["Uploaded twice"]
    for _ in range(2):
        add(gstr_1(totals=totals, month="022025"))
    assert names(session, client, claim) == ["Uploaded twice"] * 2


def test_what_is_wrong_with_a_gstr_1(session, client, claim, add):
    add(gstr_1(*SALES, filed=None), place=FileKind.GSTR_1)
    add(gstr_1(*SALES, gstin=samples.OTHER_CLIENT))
    add(gstr_1(*SALES, month="022025"))
    assert names(session, client, claim) == ["Not filed", "Another GSTIN", "Wrong month"]


def test_the_place_helps_only_if_the_file_doesnt_say(session, store, client, claim):
    def place(content, kind):
        args = (session, store, client, claim.id, "file", content)
        file = add_file(*args, place=kind, today=TODAY)
        return file.kind, file.error_name, file.error_line

    from_portal = "Upload the GSTR-1 as downloaded from the portal"
    assert place(b"?", FileKind.GSTR_1) == (None, "Can't read", from_portal)
    other = samples.to_bytes(samples.master(MARCH.master_rows))
    assert place(other, FileKind.GSTR_1) == (None, "Wrong file", from_portal)
    assert place(samples.to_bytes(two_b()), FileKind.GSTR_1)[0] is FileKind.TWO_B
    book = samples_of_sales.sales_register(SALES)
    book.active["A1"], book.active.title = "Report", "Sheet1"
    assert place(samples.to_bytes(book), FileKind.SALES)[0] is FileKind.SALES


def test_each_register_goes_to_its_own_side(session, claim, add):
    add(samples.register(MARCH.items))
    add(samples_of_sales.sales_register(SALES))
    bought, sold = (
        {item.number for item in list_register_items(session, claim, kind)}
        for kind in (FileKind.REGISTER, FileKind.SALES)
    )
    assert bought == {"NS/2207", "NS/2215", "KA 5481"}
    assert sold == {"SF/101", "SF/102", "SF/103"}
