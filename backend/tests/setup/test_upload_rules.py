from datetime import date

import pytest

from app.core.dates import Month
from app.core.file_kind import FileKind
from app.core.finding import Finding
from app.setup.upload_rules import UploadedFile, check_upload
from tests.samples.workbooks import CLIENT, OTHER_CLIENT

FEB, MAR, APR = Month(2025, 2), Month(2025, 3), Month(2025, 4)
A, B = ("Invoice", "S1", "1", "2024-25"), ("Invoice", "S1", "2", "2024-25")


def two_b(id=1, month=MAR, gstin=CLIENT, latest=date(2025, 3, 31), documents=(A,), **more):
    return UploadedFile(id, FileKind.TWO_B, None, month, gstin, latest, frozenset(documents))


def register(id=5, fingerprint="one"):
    return UploadedFile(id, FileKind.REGISTER, fingerprint=fingerprint)


def check(*files, months=(MAR,), final=True, own=True):
    result = check_upload(files, months, CLIENT, final_2b_ticked=final, register_ticked=own)
    return [
        (where, finding.name, finding.line)
        for part in (result.files, result.missing, result.ticks)
        for where, finding in part.items()
    ]


def test_ready_with_or_without_a_register():
    assert check(two_b()) == check(two_b(), register()) == []


def test_2b_missing():
    assert check() == [(MAR, "2B missing", "Upload March 2025")]
    assert check(two_b(), months=(MAR, APR)) == [(APR, "2B missing", "Upload April 2025")]


def test_outside_the_claim():
    line = "This is February 2025's 2B. Upload March 2025"
    assert (1, "Outside the claim", line) in check(two_b(month=FEB))
    line = "This is February 2025's 2B. Remove it"
    assert check(two_b(), two_b(2, month=FEB)) == [(2, "Outside the claim", line)]


def test_another_gstin():
    line = f"This 2B is for {OTHER_CLIENT}. Upload this client's"
    assert check(two_b(gstin=OTHER_CLIENT)) == [(1, "Another GSTIN", line)]


def test_a_later_document_means_the_wrong_month():
    line = "It has a bill dated 01-04-2025, after March 2025"
    assert check(two_b(latest=date(2025, 4, 1))) == [(1, "Wrong month", line)]


def test_an_earlier_document_is_fine():
    assert check(two_b(latest=date(2025, 2, 10))) == check(two_b(latest=None)) == []


def test_several_files_for_one_month():
    assert check(two_b(), two_b(2, documents=[B])) == []
    line = "Remove one March 2025 file"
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
    line = "Remove one, or its items will double"
    found = check(two_b(), register(), register(6), register(7, "another"))
    assert found == [(6, "Uploaded twice", line)]


def test_register_tick():
    line = "Tick it, or remove the register"
    assert check(two_b(), register(), own=False) == [(FileKind.REGISTER, "Client not ticked", line)]
    assert check(two_b(), own=False) == []


def test_one_bad_file_does_not_hide_another():
    broken = UploadedFile(1, FileKind.REGISTER, Finding("Can't read the file", "Upload"))
    found = check(broken, two_b(2, latest=date(2025, 4, 1)))
    assert [(where, name) for where, name, _ in found] == [
        (1, "Can't read the file"),
        (2, "Wrong month"),
    ]
