"""Tests for renewing one part of a live page (``lib.renew_page``)."""

from __future__ import annotations

import pytest

from lib.description_parts import specs_lines, split
from lib.generator import _assemble_description, _labels
from lib.records import LocalisedText, PlanClassification, PlanRow, ProductRecord
from lib.renew_page import RenewRefusedError, description_field, is_partial, preview, renewed

USPS = ["Live slogan", "Live punt"]


def _product(**overrides: object) -> ProductRecord:
    base: dict[str, object] = {
        "gtin": "08713195006109",
        "brand": "Noviplast",
        "product_name": LocalisedText(values={"nl": "Pet spa", "fr": "Pet spa"}),
        "net_content": "2 H87",
        "extras": {"material": "kunststof"},
    }
    base.update(overrides)
    return ProductRecord(**base)


def _row(product: ProductRecord, *renew: str, language: str = "nl") -> PlanRow:
    return PlanRow(
        gtin=product.gtin,
        language=language,
        classification=PlanClassification.CHANGED,
        title="Pet spa",
        slug="p-08713195006109",
        content_hash="h",
        target_url="https://x.test/p/",
        product=product,
        renew=renew,
    )


def _live(language: str = "nl", net: str = "1 H87", material: str = "kunststof") -> str:
    return _assemble_description(
        USPS, _product(net_content=net, extras={"material": material}), language, "nl"
    )


def test_only_a_row_renewing_one_part_is_partial() -> None:
    product = _product()

    assert is_partial(_row(product, "specs"))
    assert is_partial(_row(product, "copy"))
    assert not is_partial(_row(product, "specs", "copy"))
    assert not is_partial(_row(product))


def test_specs_only_writes_the_live_copy_with_todays_specs() -> None:
    product = renewed(_row(_product(), "specs"), _live(net="1 H87"), "nl")

    assert product.generated_description is not None
    assert product.generated_description.values["nl"] == _assemble_description(
        USPS, _product(), "nl", "nl"
    )
    assert product.generated_tagline is None  # the tagline fields are not written


def test_specs_only_in_french_keeps_the_live_material_without_a_translation() -> None:
    live = _live("fr", material="plastique")

    product = renewed(_row(_product(), "specs", language="fr"), live, "nl")

    assert product.generated_description is not None
    lines = specs_lines(product.generated_description.values["fr"], _labels("fr"))
    assert lines is not None
    assert "Matériau: plastique" in lines
    assert lines[0].startswith("2")


def test_specs_only_in_french_takes_a_translation_this_run_made() -> None:
    translated = _product(
        extras_localised={"material": LocalisedText(values={"nl": "kunststof", "fr": "plastique"})}
    )
    live = _live("fr", material="ancien")

    product = renewed(_row(translated, "specs", language="fr"), live, "nl")

    assert product.generated_description is not None
    assert "Matériau: plastique" in product.generated_description.values["fr"]


def test_copy_only_keeps_the_live_specs() -> None:
    new = _assemble_description(["Nieuwe slogan", "Nieuw"], _product(), "nl", "nl")
    with_copy = _product(
        generated_tagline=LocalisedText(values={"nl": "Nieuwe slogan"}),
        generated_description=LocalisedText(values={"nl": new}),
    )
    live = _live(net="1 H87")

    product = renewed(_row(with_copy, "copy"), live, "nl")

    assert product.generated_description is not None
    written = product.generated_description.values["nl"]
    assert written.startswith("<p><strong>Nieuwe slogan</strong></p>")
    live_parts = split(live, _labels("nl"))
    assert live_parts is not None and live_parts.technische is not None
    assert written.endswith(live_parts.technische)


def test_a_hand_edited_page_is_refused_for_either_part() -> None:
    new = _assemble_description(["Nieuw"], _product(), "nl", "nl")
    with_copy = _product(generated_description=LocalisedText(values={"nl": new}))

    with pytest.raises(RenewRefusedError, match="edited by"):
        renewed(_row(_product(), "specs"), "<p>Handgeschreven</p>", "nl")
    with pytest.raises(RenewRefusedError, match="edited by"):
        renewed(_row(with_copy, "copy"), "<p>Handgeschreven</p>", "nl")


def test_copy_only_without_new_copy_is_refused() -> None:
    with pytest.raises(RenewRefusedError, match="no new copy"):
        renewed(_row(_product(), "copy"), _live(), "nl")


def test_the_description_field_is_found_by_its_source() -> None:
    acf_map = {"product_title": "generated_tagline", "product_description": "generated_description"}

    assert description_field(acf_map) == "product_description"
    assert description_field({"product_title": "generated_tagline"}) is None


def test_the_dry_run_names_what_is_renewed_and_what_is_kept() -> None:
    specs = preview(_row(_product(), "specs"), "nl")
    french = preview(_row(_product(), "specs", language="fr"), "nl")

    assert specs is not None and "2 Stuk" in specs and "kept" in specs
    assert french is not None and "material line already on the page is kept" in french
    assert preview(_row(_product(), "copy"), "nl") is not None
    assert preview(_row(_product(), "specs", "copy"), "nl") is None
