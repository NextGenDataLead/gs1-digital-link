"""QR codes only — the Data screen's fourth choice in step 4, which is not a run.

Chosen in step 4, it sits **apart** from both / links / pages and is never one of them: those
write to the live site or to GS1, so they are saved with the selection, and Preflight, a dry run
and a confirmation come before anything runs (:mod:`lib.gates`). This writes local files only
(:mod:`lib.qr_only`), so it is held on the screen and never saved as the batch's run type, and
Make QR codes saves no selection — making QR codes must not change what the next run reads.

The barcodes are step 5's ticked ones, plus any typed into a folded box for barcodes not on the
list. It runs the same command a terminal would, ``python -m scripts.render_qr``, through
:mod:`ui.runner` like every other button.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any, Final

from nicegui import ui

from ui import DATA_ROOT, runner, theme

#: What separates barcodes in the box: new lines (a column pasted from Excel), spaces, commas,
#: semicolons. Nothing else, so ``8713-195…`` stays one token and is refused by name.
_SEPARATORS: Final = re.compile(r"[\s,;]+")

#: Step 4's words for the choice, and the band under it once picked.
LABEL: Final = "QR codes only — no run, nothing published"
NOTE: Final = (
    "No run and nothing published: QR files for the ticked barcodes, on this computer. A till "
    "reads them now; a phone reaches the product page once the product has a GS1 link — the same "
    "printed code, no reprint. For a barcode that is not the client's own, only its brand owner "
    "decides where a phone goes."
)


def offer_text(count: int) -> str:
    """The line under a links batch's problems that points its products with no page at QR codes.

    Pure, so the words are pinned. Not automatic in the links run, on purpose: a QR code from a
    links run means "leads to the page", and making one for a product with no page is its own job.
    """
    has = "product has" if count == 1 else "products have"
    them = "it" if count == 1 else "them"
    return (
        f"{count} ticked {has} no page online yet, so this links run leaves {them} out. "
        f"{'It' if count == 1 else 'They'} can still get a QR code: switch to QR codes only. All "
        "your ticks are kept there, so untick the products you do not want a code for. A till "
        "reads the code at once; a phone reaches the page once the page is online and the link "
        "is made."
    )


def offer_label() -> str:
    """The button beside :func:`offer_text`. Pure."""
    return "Switch to QR codes only"


def offer(barcodes: list[str], switch: Callable[[], None]) -> None:
    """Draw the pointer: what is wrong, in a warning, and a button that switches step 4."""
    theme.band(offer_text(len(barcodes)), "warn")
    theme.quiet_action(offer_label(), switch)


def split_barcodes(text: str) -> list[str]:
    """The barcodes in what was typed or pasted, in order, blanks dropped. Not validated here:
    the command refuses a wrong one by name, which says more than a box that will not accept it."""
    return [token for token in _SEPARATORS.split(text) if token]


def combined(ticked: list[str], typed: list[str]) -> list[str]:
    """The ticked barcodes, then the typed ones, each once, in that order. Pure.

    Compared as typed: a 13-digit barcode typed for a ticked row's 14-digit one makes the same file
    twice, which is harmless — the command names files by GTIN-14.
    """
    return list(dict.fromkeys([*ticked, *typed]))


def extra_box() -> Callable[[], list[str]]:
    """The folded box for barcodes not on the list. Returns what reads it."""
    with ui.expansion("Barcodes not on the list").classes("w-full").props("dense"):
        ui.label(
            "For a barcode that is not on your product list: type or paste it here. Make QR "
            "codes makes these too, with the ticked ones."
        ).classes("note")
        box = (
            ui.textarea(label="Barcodes", placeholder="One per line, or paste a column from Excel")
            .classes("w-full mt-2")
            .props("outlined autogrow")
        )
    return lambda: split_barcodes(box.value or "")


async def make(
    cid: str, barcodes: list[str], result: ui.element, *, wanted: Callable[[], bool]
) -> None:
    """Run the QR command for these barcodes and show what it made, in ``result`` — if, once it
    has run, ``wanted()`` still says the screen is showing QR codes only. The files are made
    either way; the toast says so when the result is not drawn."""
    result.clear()
    if not barcodes:
        theme.notify_warning("Tick a product, or type a barcode in the box, first.")
        return
    payload, outcome = await runner.run_json_off_the_loop(runner.render_qr_argv(cid, barcodes))
    if not wanted():
        theme.notify_ok("The QR codes were made; choose QR codes only again to see the result.")
        return
    result.clear()
    with result:
        _show(payload, outcome)


def _show(payload: Any, outcome: runner.CommandResult) -> None:
    """What was made, what was refused and why, and where the files are."""
    theme.command(outcome.argv)
    if not isinstance(payload, dict):
        theme.band("The QR command did not return a readable result.", "danger")
        ui.label(outcome.stderr or outcome.stdout or "(no output)").classes("console")
        return
    made: list[dict[str, Any]] = payload.get("made", [])
    refused: list[dict[str, Any]] = payload.get("refused", [])
    folder = DATA_ROOT / str(payload.get("folder", ""))
    if made:
        theme.band(f"Made QR codes for {len(made)} barcode(s), in {folder}.")
    if refused:
        theme.band(f"{len(refused)} not made — check these barcodes:", "warn")
        for entry in refused:
            ui.label(str(entry.get("reason", entry.get("barcode", "")))).classes("note")
    if made:
        theme.quiet_action("Open the QR folder", lambda: runner.open_in_default_app(folder))
