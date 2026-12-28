from datetime import date

import pytest

from app.lists import blocked_credit
from app.lists.blocked_credit import BlockedItem, items_to_ask

MARCH = date(2025, 3, 3)


@pytest.mark.parametrize(
    ("hsn", "codes"),
    [
        ("87032291", ["8703"]),
        ("9971", ["997132", "997133", "997134", "997135"]),
        ("996333", ["99633"]),
        ("9963", ["99633"]),
        ("38245010", ["38245010"]),
        ("3824", ["38245010"]),
        ("38245090", []),
        ("640610", []),
        ("", []),
    ],
)
def test_items_to_ask(hsn, codes):
    assert sorted(item.code for item in items_to_ask(hsn, MARCH)) == codes


def make(code, start=None, end=None):
    return BlockedItem(code, "Item", "(a)", "Ask", "", start, end)


def test_the_longest_code_is_used(monkeypatch):
    monkeypatch.setattr(blocked_credit, "all_items", lambda: (make("8703"), make("870322")))
    assert [item.code for item in items_to_ask("87032291", MARCH)] == ["870322"]


def test_a_code_can_change_from_a_date(monkeypatch):
    old = make("9971", end=date(2027, 3, 31))
    new = make("9971", start=date(2027, 4, 1))
    monkeypatch.setattr(blocked_credit, "all_items", lambda: (old, new))
    assert items_to_ask("9971", date(2027, 3, 31)) == (old,)
    assert items_to_ask("9971", date(2027, 4, 1)) == (new,)
