"""The outward side of the summary and of the JSON."""

from dataclasses import fields, replace
from datetime import date
from decimal import Decimal as D
from random import Random

import pytest

from app.core.finding import Refused
from app.export import claim as export
from app.export.reversals import FIELDS, read_reversals
from app.export.summary import Totals
from app.inward.claim import fill_claim as fill_inward
from app.inward.review.side import INWARD
from app.outward.review import actions
from app.outward.review.side import OUTWARD
from app.review.listing import Filter, list_rows
from app.review.marks import Choice
from app.setup.claims import NotAllowed
from app.setup.master import upload_master
from app.storage.tables import ClaimStatus
from tests.export import utility
from tests.outward.review import Review, random_change
from tests.samples import sales as samples
from tests.samples import workbooks
from tests.samples.sales import ASTER, BIRCH, CASH, CEDAR, CREDIT, DEBIT, GLUE, SANDAL_A, Sale
from tests.setup.common import TODAY

BAG = replace(SANDAL_A, name="BAG", hsn="4202", amount=500)
NAMELESS = replace(SANDAL_A, name="SANDAL C", hsn="")


def one(number="SF/1", lines=(SANDAL_A,), buyer=ASTER, on="04-03-2025", **more):
    return Sale(buyer, number, on, lines, **more)


@pytest.fixture
def opened(session, store, client):
    """With the inward side filled and nothing to correct in it."""
    rows = workbooks.march().master_rows
    upload_master(session, client, workbooks.to_bytes(workbooks.master(rows)))

    def open_claim(sales, lines=None, totals=(), **others):
        review = Review(session, store, client, sales, lines, totals, **others)
        fill_inward(session, client, review.claim.id)
        args = session, INWARD, client, review.claim.id
        for shown in list_rows(*args, only=Filter.ERRORS).rows:
            shown.invoice.left_out = True
        session.flush()
        return review

    return open_claim


def summary(review):
    args = review.session, review.client, review.claim.id
    return export.show_summary(*args, today=TODAY).outward


def create(review):
    """The one file, and what's in it."""
    none = read_reversals(dict.fromkeys(FIELDS, "0"))
    args = review.session, review.store, review.client, review.claim.id
    [file] = export.create_files(*args, review.claim.version, none, today=TODAY)
    return file, export.read_exported(*args, file.id)[1]


def signed(sales, totals=()):
    """What GSTR-1 has, added up here from the samples."""
    each = [(-1 if s.kind == CREDIT else 1, line) for s in sales for line in s.rates]
    each += [(1, line) for line in totals]
    names = ("txval", "iamt", "camt", "samt", "csamt")
    amounts = [sum(sign * D(str(line.get(n, 0))) for sign, line in each) for n in names]
    return Totals(*amounts, sum(amounts[1:]))


def test_an_unchanged_claim_equals_gstr1(opened):
    sales = [*samples.march(), one("CN/1", kind=CREDIT), one("DN/1", kind=DEBIT, cess=5)]
    small = [samples.small(1000, 12), samples.small(500, 12, igst=True)]
    walk_in = [
        one("C/1", buyer=CASH),
        one("C/2", (replace(SANDAL_A, amount=500),), CASH, igst=True),
    ]
    review = opened(sales, [*samples.march(), *walk_in], small)
    for number in ("CN/1", "DN/1"):
        review.type(number, "hsn", "640299")
    found = summary(review)
    assert found.in_1a == found.in_gstr1 == signed(sales, small)
    assert found.changed_total == found.left_out_total == Totals()
    assert found.values_changed == found.left_out == found.only_in_register == []
    assert (found.invoices, found.rows) == (6, 8)
    assert (found.added.documents, found.credit_notes.documents) == (5, 1)

    file, text = create(review)
    statement = utility.read(text)
    assert utility.errors(statement, TODAY) == []
    assert text.decode() == utility.written_by_utility(statement)
    outward = [i for i in statement["stmt01A"] if "ohsn" in i]
    assert len(outward) == 6
    assert statement["stmt01A"][-6:] == outward  # after inward
    assert outward[-1] == {
        "sno": str(file.invoices), "ostype": "B2C-Small", "odtype": "Invoice/Bill of Entry",
        "oinum": "B2COTH", "oidt": "01-07-2017",
        "ohsn": [{"hnum": "640299", "txRt": 12, "txVal": 1500, "iamt": 60, "samt": 60,
                  "camt": 60, "cess": 0}],
    }  # fmt: skip


def test_every_list(opened):
    nil = replace(SANDAL_A, name="BOOK", rate=0, amount=70)
    sales = [
        one("SF/001"),
        one("SF/2"),
        one("SF/3"),
        one("SF/4"),
        one("SF/5", (NAMELESS,)),
        one("SF/6", on="28-03-2025"),
        one("SF/7", (nil,)),
        one("CN/1", kind=CREDIT, buyer=CEDAR),
    ]
    register = [
        one("SF-1"),
        *[one("SF/2")] * 2,
        one("SF/3", (replace(SANDAL_A, rate=18),)),
        one("SF/4", buyer=BIRCH),
        one("SF/5", (NAMELESS,)),
        one("X/1", (GLUE,), BIRCH),
        one("C/1", buyer=CASH),
    ]
    review = opened(sales, register)
    review.type("SF/5", "hsn", "4202")
    review.type("CN/1", "hsn", "4203")
    review.type("SF/6", "hsn", "640299")
    review.type("SF/6", "value", "1000.50")
    found = summary(review)
    assert [(c.about.number, c.register_number) for c in found.close_matches] == [
        ("SF/001", "SF-1")
    ]
    assert [(r.about.number, r.times) for r in found.repeats_removed] == [("SF/2", 2)]
    assert [(r.about.number, r.old, r.new) for r in found.rates_changed] == [("SF/3", "18%", "12%")]
    assert [(g.about.number, g.register_gstin) for g in found.other_gstins] == [("SF/4", BIRCH[1])]
    assert [(h.item, h.about and h.about.number, h.hsn, h.rows) for h in found.hsns_given] == [
        ("SANDAL C", None, "4202", 1),
        ("", "SF/6", "640299", 1),
        ("", "CN/1", "4203", 1),
    ]
    assert [(c.about.number, c.column, c.old, c.new) for c in found.values_changed][:1] == [
        ("SF/6", "Taxable Value", "1,000.00", "1,000.50")
    ]
    assert [entry.number for entry in found.only_in_register] == ["C/1", "X/1"]
    assert found.dates_not_covered == [date(2025, 3, 28)]
    assert [(w.about.number, w.value) for w in found.without_tax] == [("SF/7", 70)]


def test_left_out(opened):
    review = opened([one(), one("CN/1", kind=CREDIT)], [one()],
                    [samples.small(1000, 18), samples.small(-200, 12)])  # fmt: skip
    review.leave_out("CN/1")
    review.type("B2COTH", "hsn", "4202")
    review.leave_out_row(1)
    found = summary(review)
    assert [(o.about.type, o.value, o.tax) for o in found.left_out] == [
        ("Credit Note", 1000, 120),
        ("B2C-Small", -200, -24),
    ]
    assert found.left_out_total.value == -1200
    assert found.changed_total == Totals()
    assert found.in_1a.value == found.in_gstr1.value + 1200
    _, text = create(review)
    assert utility.errors(utility.read(text), TODAY) == []


def test_b2c_small_changed(opened):
    review = opened([one()], [one(), one("C/1", (SANDAL_A, BAG), CASH)],
                    [samples.small(1400, 12)])  # fmt: skip
    review.type("B2COTH", "value", "899.50")
    found = summary(review)
    assert [(c.column, c.old, c.new) for c in found.values_changed][:1] == [
        ("Taxable Value at 12%", "1,400.00", "1,399.50")
    ]
    assert found.changed_total.value == D("-0.50")


def test_what_stops_the_export(opened):
    review = opened([one(), one("SF/2", (BAG,))])
    review.type("SF/2", "hsn", "")
    with pytest.raises(Refused) as refused:
        summary(review)
    assert refused.value.findings[0].line == "Correct 1 row in Review"
    review.undo()
    for number in ("SF/1", "SF/2"):
        review.leave_out(number)
    with pytest.raises(Refused) as refused:
        summary(review)
    assert [f.line for f in refused.value.findings] == ["Every outward invoice was left out"]


def test_a_gstr1_without_invoices(opened):
    with pytest.raises(Refused) as refused:
        summary(opened([], [one()]))
    assert [f.line for f in refused.value.findings] == ["GSTR-1 has no invoices"]


@pytest.mark.parametrize("seed", range(8))
def test_every_difference_from_gstr1_is_listed(opened, seed):
    """After any changes by the client, once what's still wrong is left out."""
    random = Random(seed)
    sales = [*samples.march(), one("SF/7", (NAMELESS, BAG), cess=5), one("SF/8", (NAMELESS,)),
             one("CN/1", kind=CREDIT), one("DN/2", kind=DEBIT, buyer=BIRCH)]  # fmt: skip
    small = [samples.small(1400, 12), samples.small(300, 18)]
    review = opened(sales, [*sales[:3], sales[4], one("C/1", (SANDAL_A, BAG), CASH)], small)
    for _ in range(15):
        try:
            random_change(review, random)
        except NotAllowed:
            continue
    for _ in range(40):
        rows = review.page(only=Filter.ERRORS).rows
        if not rows:
            break
        shown, args = rows[0], (review.session, review.client, review.claim.id)
        if shown.alone:
            actions.leave_out_row(*args, shown.row.id, shown.row.version, out=True)
        else:
            actions.leave_out(*args, shown.invoice.id, shown.invoice.version, out=True)
    if not review.page().counts[Filter.READY]:
        return
    found = summary(review)
    assert found.in_gstr1 == signed(sales, small)
    for field in fields(Totals):
        each = [getattr(t, field.name) for t in (
            found.in_gstr1, found.left_out_total, found.changed_total, found.in_1a)]  # fmt: skip
        assert each[0] - each[1] + each[2] == each[3]
    _, text = create(review)
    assert utility.errors(utility.read(text), TODAY) == []
    assert review.claim.status is ClaimStatus.EXPORTED
    OUTWARD.recheck(review.session, review.client, review.claim, None, today=TODAY)


def test_use_gstr1_amounts_leaves_no_difference(opened):
    review = opened([one()], [one(lines=(replace(SANDAL_A, amount=900),))])
    review.choose("SF/1", Choice.USE_GSTR1)
    assert summary(review).values_changed == []
