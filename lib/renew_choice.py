"""What the Content screen chose to renew on live pages, kept beside the batch for the plan.

Operator, 2026-12-11: renewing a live page offers two run-wide boxes, **Specs** (the Technische
details: net content, dimensions, material — from GS1 data) and **Copy** (the tagline and
Eigenschappen — written by the AI), in any combination, for the products ticked in the Content
screen's override. The plan that runs later on the Publish screen must renew exactly that, so the
choice is written down here rather than held by the screen that made it.

Kept as a sidecar of the saved selection, the way :mod:`lib.ticked_snapshot` keeps the Data
screen's ticks: with the selection's sha256, and read back **only when that still matches**. A
selection saved again since is another batch, and must not borrow this one's renewal.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from lib.provenance import sha256_of
from lib.records import RENEW_COPY as COPY
from lib.records import RENEW_PARTS as PARTS
from lib.records import RENEW_SPECS as SPECS

if TYPE_CHECKING:
    from pathlib import Path

_VERSION: Final = 1
_SUFFIX: Final = ".renew.json"


@dataclass(frozen=True)
class Renewal:
    """The ticked live products, and which parts of their pages to renew."""

    gtins: tuple[str, ...]
    specs: bool
    copy: bool

    @property
    def parts(self) -> tuple[str, ...]:
        """The chosen parts, in :data:`PARTS` order."""
        chosen = {SPECS: self.specs, COPY: self.copy}
        return tuple(part for part in PARTS if chosen[part])


def path_for(selection: Path) -> Path:
    """Where ``selection``'s renewal lives: ``selections.xlsx`` → ``selections.renew.json``."""
    return selection.with_name(selection.stem + _SUFFIX)


def write(selection: Path, choice: Renewal) -> Path:
    """Keep ``choice`` for the selection at ``selection``. Returns the sidecar's path.

    A choice that renews nothing — no product, or no part — removes the file instead: left behind,
    an empty choice would read as "the operator chose nothing" rather than "no choice was made".
    """
    path = path_for(selection)
    if not choice.gtins or not choice.parts:
        path.unlink(missing_ok=True)
        return path
    payload = {
        "v": _VERSION,
        "selection_sha256": sha256_of(selection),
        "gtins": list(choice.gtins),
        "specs": choice.specs,
        "copy": choice.copy,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def read(selection: Path) -> Renewal | None:
    """The renewal kept for ``selection``'s current content, or ``None``."""
    try:
        data = json.loads(path_for(selection).read_text(encoding="utf-8"))
        if data.get("v") != _VERSION or data.get("selection_sha256") != sha256_of(selection):
            return None
        choice = Renewal(
            gtins=tuple(str(gtin) for gtin in data["gtins"]),
            specs=bool(data["specs"]),
            copy=bool(data["copy"]),
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return choice if choice.gtins and choice.parts else None
