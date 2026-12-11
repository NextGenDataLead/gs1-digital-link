"""Tests for lib/gtin.py — reading a barcode someone typed or pasted, and refusing a wrong one.

A QR made from a mistyped barcode scans perfectly and rings up the wrong product, or none. So the
check digit is checked before anything is drawn; the prefix is not (whose barcode it is, is GS1's
to say — see the QR-only command).
"""

from __future__ import annotations

import pytest

from lib.gtin import InvalidBarcode, check_digit, to_gtin14


@pytest.mark.parametrize(
    ("body", "digit"),
    [
        ("871319500292", "7"),  # EAN-13 8713195002927 (Easy Glove)
        ("0871319500047", "3"),  # GTIN-14 of 8713195000473
        ("9638507", "4"),  # EAN-8 96385074
    ],
)
def test_check_digit(body: str, digit: str) -> None:
    assert check_digit(body) == digit


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("8713195002927", "08713195002927"),
        ("08713195002927", "08713195002927"),
        ("  8713195002927 ", "08713195002927"),
        ("96385074", "00000096385074"),
        ("036000291452", "00036000291452"),  # UPC-A
    ],
)
def test_a_valid_barcode_becomes_its_gtin14(typed: str, expected: str) -> None:
    assert to_gtin14(typed) == expected


def test_a_wrong_check_digit_is_refused_and_says_which_digit_was_expected() -> None:
    with pytest.raises(InvalidBarcode, match="last digit should be 7"):
        to_gtin14("8713195002928")


@pytest.mark.parametrize("typed", ["871319500292", "87131950029270", "123", ""])
def test_a_wrong_length_is_refused(typed: str) -> None:
    # 12 digits is a valid UPC-A length, so pick a 12-digit string whose check digit fails —
    # and lengths no GTIN has.
    with pytest.raises(InvalidBarcode):
        to_gtin14(typed)


@pytest.mark.parametrize("typed", ["8713195OO2927", "8713-195002927", "8713195002927.0"])
def test_anything_but_digits_is_refused(typed: str) -> None:
    with pytest.raises(InvalidBarcode, match="digits only"):
        to_gtin14(typed)
