"""Tests for splitting a live description into its parts (``lib.description_parts``).

Pinned against the generator's own assembly: what :func:`lib.generator._assemble_description`
writes must split back into the parts it was built from, and anything it did not write is refused
rather than guessed at — a renewal that guessed would rewrite a hand-edited page.
"""

from __future__ import annotations

from lib.description_parts import (
    Parts,
    join,
    specs_lines,
    split,
    with_live_specs,
    with_specs,
)
from lib.generator import _assemble_description, _labels, technische_block
from lib.records import LocalisedText, ProductRecord

NL = _labels("nl")
FR = _labels("fr")


def _product(net: str = "1 H87", material: str = "kunststof") -> ProductRecord:
    return ProductRecord(
        gtin="08713195006109",
        brand="Noviplast",
        product_name=LocalisedText(values={"nl": "Pet spa"}),
        net_content=net,
        extras={
            "material": material,
            "dim_height": "100 MMT",
            "dim_width": "50 MMT",
            "dim_depth": "20 MMT",
        },
    )


USPS = ["Verzorg je huisdier", "Borstel & vernevelaar in één", "Voor elke vacht"]


def test_the_generators_own_description_splits_into_its_three_parts() -> None:
    description = _assemble_description(USPS, _product(), "nl", "nl")

    parts = split(description, NL)

    assert parts is not None
    assert parts.head == "<p><strong>Verzorg je huisdier</strong></p>"
    assert parts.eigenschappen is not None and "Voor elke vacht" in parts.eigenschappen
    assert parts.technische is not None and "Materiaal: kunststof" in parts.technische
    assert join(parts) == description


def test_a_description_without_bullets_or_specs_splits_to_the_head_alone() -> None:
    parts = split("<p><strong>Alleen een slogan</strong></p>", NL)

    assert parts == Parts(head="<p><strong>Alleen een slogan</strong></p>")


def test_a_hand_edited_description_is_refused() -> None:
    edited = _assemble_description(USPS, _product(), "nl", "nl") + "\n<p>Handgeschreven</p>"

    assert split(edited, NL) is None
    assert split("<p><strong>Waarom</strong><br />• Handgeschreven</p>", NL) is None
    assert split("", NL) is None
    assert split("<p>Alleen tekst</p>", NL) is None


def test_a_block_written_twice_is_refused_rather_than_one_of_them_picked() -> None:
    description = _assemble_description(USPS, _product(), "nl", "nl")
    parts = split(description, NL)
    assert parts is not None and parts.technische is not None

    assert split(description + "\n" + parts.technische, NL) is None


def test_specs_only_keeps_the_copy_word_for_word_and_takes_the_specs_from_the_feed() -> None:
    live = _assemble_description(USPS, _product(net="1 H87"), "nl", "nl")
    fresh = technische_block(_product(net="2 H87"), "nl", "nl")

    renewed = with_specs(live, fresh, NL, keep_material=False)

    assert renewed == _assemble_description(USPS, _product(net="2 H87"), "nl", "nl")


def test_specs_only_keeps_the_live_material_line_when_asked() -> None:
    """French in a Specs-only run: no translation is made, so the live line stays."""
    live = _assemble_description(USPS, _product(net="1 H87", material="plastique"), "fr", "nl")
    fresh = technische_block(_product(net="2 H87", material="kunststof"), "fr", "nl")

    renewed = with_specs(live, fresh, FR, keep_material=True)

    assert renewed is not None
    lines = specs_lines(renewed, FR)
    assert lines is not None
    assert "Matériau: plastique" in lines
    assert "Matériau: kunststof" not in lines
    assert lines[0].startswith("2")


def test_keeping_the_material_line_of_a_page_that_has_none_uses_the_feeds() -> None:
    live = _assemble_description(USPS, _product(material=""), "fr", "nl")
    fresh = technische_block(_product(material="kunststof"), "fr", "nl")

    renewed = with_specs(live, fresh, FR, keep_material=True)

    assert renewed is not None
    assert "Matériau: kunststof" in (specs_lines(renewed, FR) or [])


def test_specs_only_on_a_hand_edited_page_is_refused() -> None:
    fresh = technische_block(_product(), "nl", "nl")

    assert with_specs("<p>Handgeschreven</p>", fresh, NL, keep_material=False) is None


def test_specs_only_with_no_specs_in_the_feed_removes_the_block() -> None:
    live = _assemble_description(USPS, _product(), "nl", "nl")

    renewed = with_specs(live, None, NL, keep_material=False)

    assert renewed is not None
    assert specs_lines(renewed, NL) == []
    assert "Voor elke vacht" in renewed


def test_copy_only_takes_the_new_copy_and_keeps_the_live_specs_as_they_are() -> None:
    live = _assemble_description(USPS, _product(net="1 H87"), "nl", "nl")
    new_usps = ["Nieuwe slogan", "Nieuw punt"]
    new = _assemble_description(new_usps, _product(net="2 H87"), "nl", "nl")

    renewed = with_live_specs(new, live, NL)

    assert renewed is not None
    assert renewed.startswith("<p><strong>Nieuwe slogan</strong></p>")
    assert "Nieuw punt" in renewed
    live_specs = split(live, NL)
    assert live_specs is not None and live_specs.technische is not None
    assert renewed.endswith(live_specs.technische)


def test_copy_only_on_a_hand_edited_page_is_refused() -> None:
    new = _assemble_description(["Nieuw"], _product(), "nl", "nl")

    assert with_live_specs(new, "<p>Handgeschreven</p>", NL) is None


def test_specs_lines_read_as_text_for_the_dry_run() -> None:
    description = _assemble_description(USPS, _product(), "nl", "nl")

    assert specs_lines(description, NL) == [
        "1 Stuk",
        "Afmetingen: 100 × 50 × 20 Millimeter",
        "Materiaal: kunststof",
    ]
    assert specs_lines("<p>Handgeschreven</p>", NL) is None
