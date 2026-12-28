import pytest

from app.core.text import clean_name, clean_text


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (None, ""),
        ("  Northgate   Soles ", "Northgate Soles"),
        ("_x0004_ Primary", "Primary"),
        ("\x04 Primary", "Primary"),
        ("Fixed\nAsset", "Fixed Asset"),
        ("Fixed\u00a0\u200b Asset", "Fixed Asset"),
        (640610, "640610"),
        (640610.0, "640610"),
    ],
)
def test_clean_text(given, expected):
    assert clean_text(given) == expected


def test_name_loses_quotes_and_slashes():
    assert clean_name('M/s "Bluefern"  Packaging / ') == "Ms Bluefern Packaging"
