"""A live ``product_description`` split into the parts it was assembled from, and put back.

:func:`lib.generator._assemble_description` writes one HTML blob in three parts: the tagline
paragraph, the Eigenschappen block (both generated copy, from one model call), and the Technische
details block (net content, dimensions and material, assembled from GS1 data — no model). One
field, so until this module a page could only have all three rewritten or none: a net-content
change could not reach a live page without new marketing wording nobody asked for.

Renewing one part means reading the live blob back, keeping what was not asked for **as the raw
HTML the page carries** — not a re-rendering of its text, which would not survive an ``&amp;``
round trip — and replacing only the rest.

**Anything that is not the generator's shape is refused, never guessed at.** A block under any
other heading, text outside the blocks, no tagline paragraph, a block written twice: each means the
description was edited by hand in WordPress, and a renewal that kept "the parts it recognised"
would silently delete the rest. :func:`split` returns ``None`` and the caller holds the page.

Pure: no site, no feed. Fetching the live page is the caller's job.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

#: ``<p><strong>Heading</strong><br />• one<br />• two</p>`` — the generator's bullet block.
BLOCK: Final = re.compile(r"<p>\s*<strong>([^<]*)</strong>\s*<br\s*/?>(.*?)</p>", re.DOTALL)
#: ``<p><strong>Tagline</strong></p>`` — the paragraph the description opens with.
HEAD: Final = re.compile(r"<p>\s*<strong>[^<]*</strong>\s*</p>")
BREAK: Final = re.compile(r"<br\s*/?>")
_TAG: Final = re.compile(r"<[^>]+>")
BULLET: Final = "•"
#: How the generator joins the parts (:func:`lib.generator._assemble_description`).
_JOINER: Final = "\n"


def text(fragment: str) -> str:
    """``fragment`` as the reader sees it: tags dropped, entities decoded, whitespace collapsed."""
    return " ".join(html.unescape(_TAG.sub("", fragment)).split())


@dataclass(frozen=True)
class Parts:
    """One description's parts, each the raw HTML the page carries, or ``None`` when absent."""

    head: str
    eigenschappen: str | None = None
    technische: str | None = None


def split(description: str, labels: Mapping[str, str]) -> Parts | None:
    """``description`` as its three parts, or ``None`` when it is not the generator's shape.

    ``labels`` are the page language's block headings (:func:`lib.generator._labels`).
    """
    known = {labels["eigenschappen"]: "eigenschappen", labels["technische"]: "technische"}
    found: dict[str, str] = {}
    for match in BLOCK.finditer(description):
        part = known.get(text(match.group(1)))
        if part is None or part in found:
            return None
        found[part] = match.group(0)
    rest = BLOCK.sub("", description)
    head = HEAD.search(rest)
    if head is None or text(HEAD.sub("", rest, count=1)):
        return None
    return Parts(head.group(0), found.get("eigenschappen"), found.get("technische"))


def join(parts: Parts) -> str:
    """The description ``parts`` make, joined as the generator joins them."""
    present = (parts.head, parts.eigenschappen, parts.technische)
    return _JOINER.join(part for part in present if part)


def bullets(block: str | None) -> list[str]:
    """The bullet lines of one block as text, without the bullet mark; ``[]`` for no block."""
    match = BLOCK.fullmatch(block.strip()) if block else None
    if match is None:
        return []
    lines = (text(line).removeprefix(BULLET).strip() for line in BREAK.split(match.group(2)))
    return [line for line in lines if line]


def specs_lines(description: str, labels: Mapping[str, str]) -> list[str] | None:
    """The Technische-details lines as text — ``[]`` without the block, ``None`` if not split."""
    parts = split(description, labels)
    return None if parts is None else bullets(parts.technische)


def with_specs(
    live: str, fresh: str | None, labels: Mapping[str, str], *, keep_material: bool
) -> str | None:
    """``live`` with its Technische details replaced by ``fresh``; the copy kept word for word.

    ``fresh`` is :func:`lib.generator.technische_block` for this page, or ``None`` when the feed
    carries no specs at all (the block then goes, as a new page would have none). With
    ``keep_material`` the live block's material line is kept over the fresh one: the material is
    translated text, and a run that writes no copy translates nothing, so the fresh line would put
    the authored word on a page that already carries its translation. A page with no material line
    gets the fresh one — the generator's own fallback.
    """
    parts = split(live, labels)
    if parts is None:
        return None
    technische = fresh
    if keep_material and fresh is not None and parts.technische is not None:
        technische = _with_line_from(fresh, parts.technische, f"{labels['materiaal']}:")
    return join(Parts(parts.head, parts.eigenschappen, technische))


def with_live_specs(new: str, live: str, labels: Mapping[str, str]) -> str | None:
    """``new``'s tagline and Eigenschappen with ``live``'s Technische details, kept as they are."""
    renewed, current = split(new, labels), split(live, labels)
    if renewed is None or current is None:
        return None
    return join(Parts(renewed.head, renewed.eigenschappen, current.technische))


def _with_line_from(block: str, source: str, prefix: str) -> str:
    """``block`` with its line starting ``prefix`` replaced by ``source``'s line of that prefix.

    Left as it is when either block has no such line.
    """
    target, donor = BLOCK.fullmatch(block.strip()), BLOCK.fullmatch(source.strip())
    if target is None or donor is None:
        return block
    kept = next((raw for raw in BREAK.split(donor.group(2)) if _starts(raw, prefix)), None)
    lines = BREAK.split(target.group(2))
    if kept is None or not any(_starts(raw, prefix) for raw in lines):
        return block
    merged = "<br />".join(kept if _starts(raw, prefix) else raw for raw in lines)
    return f"<p><strong>{target.group(1)}</strong><br />{merged}</p>"


def _starts(raw: str, prefix: str) -> bool:
    return text(raw).removeprefix(BULLET).strip().startswith(prefix)
