import pytest

from app.core.hsn import check_hsn, clean_hsn, is_service
from app.core.problems import Problem


@pytest.mark.parametrize("hsn", ["0902", "6406", "640610", "64061000"])
def test_good_hsn(hsn):
    assert check_hsn(hsn) is None


@pytest.mark.parametrize("hsn", ["BOX", "64", "64061", "6406100", "392019010", "64.06", "٦٤٠٦"])
def test_bad_hsn(hsn):
    assert check_hsn(hsn) == Problem.INVALID


def test_blank_hsn():
    assert check_hsn(clean_hsn(" ")) == Problem.MISSING


def test_clean_hsn_keeps_text():
    assert clean_hsn("0902") == "0902"
    assert clean_hsn(640610) == "640610"
    assert clean_hsn(640610.0) == "640610"
    assert clean_hsn("6406 10") == "640610"


def test_service():
    assert is_service("996511")
    assert not is_service("6499")
