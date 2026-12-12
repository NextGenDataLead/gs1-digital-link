"""One live page renewed in part: its description spliced from what the page already carries.

A plan row renewing both parts (or none) is written the ordinary way, from the row's product. A
row renewing **one** part — Specs without Copy, or Copy without Specs (:data:`PlanRow.renew`) —
cannot be: the description is one field, so writing it from the row alone would either drop the
live copy or the live specs. Here the row's product gets a description made of the live page's
part that is kept and the fresh part that is renewed (:mod:`lib.description_parts`), and the
ordinary write path takes it from there.

Pure: the caller reads the live page (``WordPressClient.read_page``, by id and without ``lang=``)
and hands its description over. A description not in the generator's shape is refused with
:class:`RenewRefusedError`, and the caller holds the page rather than write half of it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from lib.description_parts import bullets, with_live_specs, with_specs
from lib.generator import _labels, material_translated, technische_block
from lib.records import RENEW_COPY, RENEW_PARTS, RENEW_SPECS, LocalisedText

if TYPE_CHECKING:
    from collections.abc import Mapping

    from lib.records import PlanRow, ProductRecord

#: The record field ``wordpress.acf_map`` feeds the description from.
_DESCRIPTION_SOURCE: Final = "generated_description"


class RenewRefusedError(RuntimeError):
    """The live page cannot be renewed in part without losing what it carries."""


def is_partial(row: PlanRow) -> bool:
    """Whether ``row`` renews one part of its live page and keeps the other."""
    return bool(row.renew) and set(row.renew) != set(RENEW_PARTS)


def description_field(acf_map: Mapping[str, str]) -> str | None:
    """The ACF field the description is written to, or ``None`` when the client maps none."""
    return next((field for field, src in acf_map.items() if src == _DESCRIPTION_SOURCE), None)


def renewed(row: PlanRow, live: str, default_language: str) -> ProductRecord:
    """``row.product`` with this language's description spliced from ``live``.

    Specs only: the live tagline and Eigenschappen, word for word, with the Technische details
    from GS1 data. A language other than the default keeps its live material line unless this
    run carries a translation of it — no copy is written, so none was made (operator,
    2026-12-11). Copy only: the row's new tagline and Eigenschappen with the live Technische
    details, as they are.

    Raises:
        RenewRefusedError: The live description is not in the generator's shape (edited by hand in
            WordPress), or a Copy renewal carries no new description.
    """
    language = row.language
    labels = _labels(language)
    product = row.product
    if RENEW_SPECS in row.renew:
        spliced = with_specs(
            live,
            technische_block(product, language, default_language),
            labels,
            keep_material=not material_translated(product, language, default_language),
        )
        kept = "tagline and Eigenschappen"
    else:
        new = product.generated_description.get(language) if product.generated_description else None
        if not new:
            raise RenewRefusedError(f"no new copy for {language} to renew the page with")
        spliced = with_live_specs(new, live, labels)
        kept = "Technische details"
    if spliced is None:
        raise RenewRefusedError(
            f"the live {language} description is not in the shape this tool writes (edited by "
            f"hand in WordPress?) — renewing only part of it would lose the {kept} or whatever "
            "else it carries; held. Renew both Specs and Copy, or fix the page in WordPress"
        )
    values = dict(product.generated_description.values) if product.generated_description else {}
    values[language] = spliced
    return product.model_copy(update={"generated_description": LocalisedText(values=values)})


def preview(row: PlanRow, default_language: str) -> str | None:
    """What a dry run says this row renews, or ``None`` when it is not a partial renewal.

    A dry run reads no page, so it names the specs the page *will* carry, not the ones it does.
    """
    if not is_partial(row):
        return None
    if RENEW_COPY in row.renew:
        return (
            "write the new tagline and Eigenschappen, keeping the Technische details already on "
            "the page"
        )
    block = technische_block(row.product, row.language, default_language)
    lines = " · ".join(bullets(block)) or "none — the block is removed"
    material = (
        ""
        if material_translated(row.product, row.language, default_language)
        else " (the material line already on the page is kept)"
    )
    return (
        f"renew only the Technische details, from GS1 data: {lines}{material}; the tagline and "
        "Eigenschappen already on the page are kept"
    )
