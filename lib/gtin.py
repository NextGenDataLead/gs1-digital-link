"""Reading a barcode a person typed or pasted: digits, a GTIN length, and the right check digit.

Only what the number itself can show is checked. **Whose** barcode it is (the company prefix) is
deliberately not: that is GS1's to say, from its licence records, and a guess from the prefix here
would be a second opinion that is sometimes wrong. See ``docs/ui-operator-shell.md``.
"""

from __future__ import annotations

from typing import Final

#: The lengths a GTIN comes in: GTIN-8, -12 (UPC-A), -13 (EAN-13) and -14.
_LENGTHS: Final = (8, 12, 13, 14)
_GTIN14_WIDTH: Final = 14


class InvalidBarcode(ValueError):  # noqa: N818 — reads as what it is: the barcode is invalid
    """The text is not a barcode; the message says why, in words for the person who typed it."""


def check_digit(body: str) -> str:
    """The GS1 check digit for ``body`` — the code without it.

    Weights alternate 3-1 from the **right**, which is why this walks the reversed string: the
    weighting is anchored to the check digit's own position, not to the code's length, so writing
    it left to right gets GTIN-13 and GTIN-14 opposite ways round.
    """
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return str((10 - total % 10) % 10)


def to_gtin14(text: str) -> str:
    """The GTIN-14 for a typed barcode, or :class:`InvalidBarcode` saying what is wrong with it.

    Surrounding spaces are forgiven; anything else that is not a digit is not, including a
    trailing ``.0`` — a spreadsheet's float is coerced where the spreadsheet is read, not here.
    """
    digits = text.strip()
    if not digits.isdigit() or not digits.isascii():
        raise InvalidBarcode(f"{text.strip() or '(blank)'}: a barcode is digits only")
    if len(digits) not in _LENGTHS:
        raise InvalidBarcode(
            f"{digits}: {len(digits)} digits — a barcode has 8, 12, 13 or 14 (an EAN has 13)"
        )
    expected = check_digit(digits[:-1])
    if digits[-1] != expected:
        raise InvalidBarcode(
            f"{digits}: the last digit should be {expected} — most likely a typing error"
        )
    return digits.zfill(_GTIN14_WIDTH)
