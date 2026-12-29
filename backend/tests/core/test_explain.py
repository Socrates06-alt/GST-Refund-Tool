import re
from pathlib import Path

import pytest

from app.core.explain import EXPLANATIONS, explain
from app.setup.blocked_credit import check_answer
from tests.samples.workbooks import CLIENT


@pytest.mark.parametrize(
    ("gstin", "said"),
    [
        ("32AAAAA0001A1Z", "This one has 14."),
        ("32AAAAA0001A1Z-", "only letters and digits"),
        ("KLAAAAA0001A1ZA", "starts with KL"),
        ("3212345ABCDE1ZA", "Here they are 12345ABCDE"),
        (CLIENT[:-1] + ("A" if CLIENT[-1] != "A" else "B"), "at least one character is mistyped"),
    ],
)
def test_what_is_wrong_with_a_gstin(gstin, said):
    assert said in explain("GSTIN invalid", gstin)


def test_what_is_wrong_with_an_hsn():
    assert explain("HSN invalid", "640").endswith("This one has 3.")
    assert explain("HSN invalid", "BOX").endswith("This one is BOX.")


def test_what_is_wrong_with_a_name_or_number():
    assert explain("Number too long", "1" * 18).endswith("This one has 18.")
    assert explain("Symbol in the number", "A_1 B").startswith(
        "This number has _ and a space in it"
    )


def test_names_that_change():
    assert "number" in explain("Taxable Value invalid")
    assert explain("Can't read the file") == ""


def test_the_lists_of_the_client_box():
    assert all(explain(found.name) for found in check_answer("", None, set()))


def test_every_error_of_a_sheet_is_in_the_docs():
    """And read the same there."""
    docs = (Path(__file__).parents[3] / "tool_order.md").read_text("utf-8")
    for name, why in EXPLANATIONS.items():
        assert re.search(rf"^\|.*{re.escape(name)}.*{re.escape(why)}", docs, re.M), name
