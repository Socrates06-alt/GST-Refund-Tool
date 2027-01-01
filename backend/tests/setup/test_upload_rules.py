from dataclasses import replace
from datetime import date

import pytest

from app.core.dates import Month
from app.core.file_kind import FileKind
from app.core.finding import Finding
from app.setup.claim_period import usual_due_date
from app.setup.upload_rules import UploadedFile, check_upload, months_of
from tests.samples.workbooks import CLIENT, OTHER_CLIENT
from tests.setup.common import TODAY

JAN, FEB, MAR, APR = (Month(2025, number) for number in range(1, 5))
A, B = ("Invoice", "S1", "1", "2024-25"), ("Invoice", "S1", "2", "2024-25")


def two_b(id=1, month=MAR, gstin=CLIENT, latest=None, documents=(A,), **more):
    return UploadedFile(id, FileKind.TWO_B, None, month, gstin, latest, frozenset(documents))


def register(id=5, fingerprint="one"):
    return UploadedFile(id, FileKind.REGISTER, fingerprint=fingerprint)


def gstr_1(id=9, month=MAR, **more):
    return replace(two_b(id, month, **more), kind=FileKind.GSTR_1)


def check(*files, months=(MAR,), final=True, own=True, closed=(), due_dates=None, picked=False):
    """Every month has its GSTR-1, unless one is given."""
    if not any(file.kind is FileKind.GSTR_1 for file in files):
        files += tuple(gstr_1(90 + n, month) for n, month in enumerate(months))
    due_dates = {month: usual_due_date(month) for month in months} | (due_dates or {})
    ticks = {"final_2b_ticked": final, "register_ticked": own, "months_picked": picked}
    result = check_upload(files, due_dates, CLIENT, why(closed), TODAY, **ticks)
    assert result.ready == (not result.findings)
    return [
        (where, finding.name, finding.line)
        for part in (result.files, result.missing, result.due_dates, result.ticks)
        for where, finding in part.items()
    ]


def why(closed):
    return lambda month: Finding("Already claimed", f"{month}") if month in closed else None


def months(*files, before=(), closed=()):
    return months_of(files, CLIENT, before, why(closed))


def test_the_2bs_give_the_months():
    assert months() == months(register()) == []
    assert months(two_b(month=MAR), two_b(2, month=FEB), two_b(3, month=FEB)) == [FEB, MAR]
    assert months(two_b(month=FEB), two_b(2, month=APR)) == [FEB, MAR, APR]
    assert months(two_b(month=FEB), two_b(2, month=APR, gstin=OTHER_CLIENT)) == [FEB]
    broken = UploadedFile(1, None, Finding("Can't read the file", "Upload"))
    assert months(broken) == []


def test_months_across_two_years():
    december, january = two_b(month=Month(2024, 12)), two_b(2, month=JAN)
    assert months(december, january) == [Month(2024, 12), JAN]


def test_a_month_that_cannot_be_claimed():
    february, march, april = two_b(month=FEB, latest=None), two_b(2), two_b(3, month=APR)
    assert months(february, march, closed=[MAR]) == [FEB]
    assert check(february, march, months=(FEB,), closed=[MAR]) == [
        (2, "Already claimed", "March 2025")
    ]
    # Nothing can be claimed across it. The claim stays with the months it had
    assert months(february, april, closed=[MAR]) == [FEB]
    assert months(february, april, before=[APR], closed=[MAR]) == [APR]
    line = "Remove this 2B, and claim April 2025 separately"
    assert check(february, april, months=(FEB,), closed=[MAR]) == [(3, "Months not together", line)]


def test_a_2b_outside_the_picked_months():
    line = "Change From or To, or remove this 2B"
    found = check(two_b(), two_b(2, month=FEB, latest=None), picked=True)
    assert found == [(2, "Not in these months", line)]


def test_without_a_2b_it_is_never_ready():
    result = check_upload(
        [register()],
        {},
        CLIENT,
        why(()),
        TODAY,
        months_picked=False,
        final_2b_ticked=True,
        register_ticked=True,
    )
    assert (result.findings, result.ready) == ([], False)


def test_each_month_has_its_own_time_limit():
    files = two_b(), two_b(2, month=APR)
    late = {MAR: date(2023, 5, 20), APR: None}
    assert check(*files, months=(MAR, APR), due_dates=late) == [
        (MAR, "Time limit over", "It's more than 2 years since the 3B due date"),
        (APR, "Due date missing", "Type the 3B due date"),
    ]


def test_ready_with_or_without_a_register():
    assert check(two_b()) == check(two_b(), register()) == []


def test_2b_missing():
    assert check() == [((FileKind.TWO_B, MAR), "2B missing", "Upload the 2B of March 2025")]
    assert check(two_b(), months=(MAR, APR)) == [
        ((FileKind.TWO_B, APR), "2B missing", "Upload the 2B of April 2025")
    ]


def test_another_gstin():
    line = f"Upload this client's 2B. This one is for {OTHER_CLIENT}"
    assert check(two_b(gstin=OTHER_CLIENT)) == [(1, "Another GSTIN", line)]


def test_a_later_document_means_the_wrong_month():
    line = "Upload the right 2B. This one has a bill of 01-04-2025"
    assert check(two_b(latest=date(2025, 4, 1))) == [(1, "Wrong month", line)]


def test_an_earlier_document_is_fine():
    assert check(two_b(latest=date(2025, 2, 10))) == check(two_b(latest=None)) == []


def test_several_files_for_one_month():
    assert check(two_b(), two_b(2, documents=[B])) == []
    line = "Remove one of the March 2025 files"
    assert check(two_b(), two_b(2, documents=[A, B])) == [(2, "Uploaded twice", line)]


def test_the_same_invoice_in_two_months_waits_for_the_review():
    both = two_b(), two_b(2, month=APR)
    assert check(*both, months=(MAR, APR)) == []


@pytest.mark.parametrize(("month", "asked"), [(Month(2024, 9), False), (Month(2024, 10), True)])
def test_final_2b_tick(month, asked):
    found = check(two_b(month=month, latest=None), months=(month,), final=False)
    tick = (FileKind.TWO_B, "Final 2B not ticked", "Tick it, or upload the final 2B")
    assert found == ([tick] if asked else [])


def test_register_uploaded_twice():
    line = "Remove one, so its items don't double"
    found = check(two_b(), register(), register(6), register(7, "another"))
    assert found == [(6, "Uploaded twice", line)]


def test_register_tick():
    line = "Tick it, or remove the registers"
    assert check(two_b(), register(), own=False) == [(FileKind.REGISTER, "Client not ticked", line)]
    assert check(two_b(), own=False) == []


def test_one_bad_file_does_not_hide_another():
    broken = UploadedFile(1, FileKind.REGISTER, Finding("Can't read the file", "Upload"))
    found = check(broken, two_b(2, latest=date(2025, 4, 1)))
    assert [(where, name) for where, name, _ in found] == [
        (1, "Can't read the file"),
        (2, "Wrong month"),
    ]


# --- GSTR-1 has the same rules ------------------------------------------------------------


def sales(id=8, fingerprint="one"):
    return UploadedFile(id, FileKind.SALES, fingerprint=fingerprint)


def test_gstr_1_missing():
    assert check(two_b(), two_b(2, APR), gstr_1(), months=(MAR, APR)) == [
        ((FileKind.GSTR_1, APR), "GSTR-1 missing", "Upload the GSTR-1 of April 2025")
    ]


def test_the_2bs_and_the_gstr_1s_give_the_months_together():
    assert months(gstr_1()) == [MAR]
    assert months(two_b(month=FEB), gstr_1(month=APR)) == [FEB, MAR, APR]


def test_errors_of_a_gstr_1():
    def only(**more):
        [(_, *found)] = check(two_b(), gstr_1(**more.pop("file", {})), gstr_1(7), **more)[:1]
        return found

    line = f"Upload this client's GSTR-1. This one is for {OTHER_CLIENT}"
    assert only(file={"gstin": OTHER_CLIENT}) == ["Another GSTIN", line]
    line = "Upload the right GSTR-1. This one has a bill of 05-04-2025"
    assert only(file={"latest": date(2025, 4, 5)}) == ["Wrong month", line]
    line = "Remove one of the March 2025 files"
    assert only() == ["Uploaded twice", line]
    line = "Change From or To, or remove this GSTR-1"
    assert only(file={"month": FEB}, picked=True) == ["Not in these months", line]
    line = "Remove this GSTR-1, and claim February 2025 separately"
    assert only(file={"month": FEB}) == ["Months not together", line]


def test_a_month_in_several_gstr_1_files():
    assert check(two_b(), gstr_1(), gstr_1(7, documents=(B,))) == []


def test_the_same_document_in_a_2b_and_a_gstr_1():
    """They're different documents, as one is bought and the other sold."""
    assert check(two_b(), gstr_1()) == []


def test_one_tick_for_both_registers():
    line = "Tick it, or remove the registers"
    tick = [(FileKind.REGISTER, "Client not ticked", line)]
    assert check(two_b(), sales(), own=False) == tick
    assert check(two_b(), register(), sales(), own=False) == tick
    assert check(two_b(), register(), sales()) == []  # even if the two are alike


def test_a_sales_register_uploaded_twice():
    line = "Remove one, so its items don't double"
    assert check(two_b(), sales(), sales(6)) == [(6, "Uploaded twice", line)]
