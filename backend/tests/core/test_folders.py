"""Which folder may use which, so that nothing is written twice or tied together by mistake."""

import re
from pathlib import Path

import pytest

APP = Path(__file__).parents[2] / "app"
MAY_USE = {
    "core": set(),
    "lists": {"core"},
    "readers": {"core"},
    "storage": {"core", "lists"},
    "setup": {"core", "lists", "readers", "storage"},
    "review": {"core", "storage", "setup"},
    "inward": {"core", "lists", "readers", "storage", "setup", "review"},
    "outward": {"core", "lists", "readers", "storage", "setup", "review"},
}


@pytest.mark.parametrize("folder", MAY_USE)
def test_a_folder_uses_only_those_below_it(folder):
    used = {
        (str(file.relative_to(APP)), other)
        for file in (APP / folder).rglob("*.py")
        for other in re.findall(r"^\s*(?:from|import) app\.(\w+)", file.read_text("utf-8"), re.M)
    }
    assert {(file, other) for file, other in used if other not in MAY_USE[folder] | {folder}} == (
        set()
    )
