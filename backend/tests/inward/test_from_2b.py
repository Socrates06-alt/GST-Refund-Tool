from decimal import Decimal as D

import pytest

from app.inward.from_2b import fill_details, is_covered
from tests.inward.common import CREDIT, DAY, SUPPLIER, fill, invoice, rows


def test_details():
    details = fill_details(invoice(name='Northgate "Soles" / Co'))
    assert details.supply_type == "Inward Supplies from Registered Persons"
    assert (details.gstin, details.name) == (SUPPLIER, "Northgate Soles Co")
    assert details.document_type == "Invoice/Bill of Entry"
    assert (details.number, details.port_code, details.date) == ("A/1", "", DAY)
    assert details.return_period == "03-2025"


def test_reverse_charge():
    supply = "Inward Supplies liable to Reverse Charge (Registered Persons)"
    assert fill_details(invoice(reverse_charge=True)).supply_type == supply


def test_what_is_unclear_stays_blank():
    unclear = fill_details(invoice(reverse_charge=None, type=None, date=None))
    assert (unclear.supply_type, unclear.document_type, unclear.date) == ("", "", None)
    [row] = rows(fill(invoice(value=None, tax=0)))
    assert (row.value, row.rate) == (None, None)


def test_taxes_that_do_not_apply_are_blank():
    [row] = rows(fill(invoice()))
    assert (row.value, row.igst, row.cgst, row.sgst, row.cess) == (50000, None, 4500, 4500, None)
    assert row.total_tax == 9000


def test_a_credit_note_is_positive():
    [row] = rows(fill(invoice(value=-1000, tax=-180, cess=-10, type=CREDIT)))
    assert (row.value, row.cgst, row.cess, row.total_tax) == (1000, 90, 10, 190)


def test_a_minus_on_an_invoice_is_kept_for_the_review():
    assert rows(fill(invoice(value=-1000, tax=0)))[0].value == D("-1000")


@pytest.mark.parametrize(
    ("kind", "covered"), [("Regular", True), ("", True), ("SEZ supplies with payment", False)]
)
def test_invoice_types(kind, covered):
    assert is_covered(invoice(invoice_type=kind).document) is covered
