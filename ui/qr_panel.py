"""The Data screen's *QR codes* section: QR files for barcodes, with no run.

Not a fourth run type, and kept out of step 4 on purpose. The three run types write to the live
site or to GS1, so they go through Preflight, a dry run and a confirmation. This writes local files
only (:mod:`lib.qr_only`), so it needs none of that, and offering it among them would make the
permanent choices easier to misread. It runs the same command a terminal would,
``python -m scripts.render_qr``, through :mod:`ui.runner` like every other button.
"""

from __future__ import annotations

import re
from typing import Any, Final

from nicegui import ui

from lib.config import ClientConfig
from lib.errors import ProcessListError
from lib.qr_only import list_barcodes
from ui import DATA_ROOT, runner, theme

#: What separates barcodes in the box: new lines (a column pasted from Excel), spaces, commas,
#: semicolons. Nothing else, so ``8713-195…`` stays one token and is refused by name.
_SEPARATORS: Final = re.compile(r"[\s,;]+")

_EXPLAIN: Final = (
    "A QR code for each barcode, without a page, a GS1 link or a run. A till reads the code as "
    "the barcode, so it can go on the packaging now. A phone that scans it reaches the product "
    "page only once the barcode has a GS1 link; until then it shows GS1's 'Not Found'. When the "
    "link is made, the same printed code starts working: no reprint. Nothing is written to the "
    "website or to GS1. The files are the same ones a links run makes. For a barcode that is not "
    "the client's own, the code is still made, but only that brand owner decides where a phone "
    "goes."
)


def split_barcodes(text: str) -> list[str]:
    """The barcodes in what was typed or pasted, in order, blanks dropped. Not validated here:
    the command refuses a wrong one by name, which says more than a box that will not accept it."""
    return [token for token in _SEPARATORS.split(text) if token]


def section(cfg: ClientConfig, cid: str) -> None:
    """Draw the section: a box for barcodes, a way to fill it from the list, and the button."""
    with theme.section("QR codes", anchor="qr", explain=_EXPLAIN):
        ui.label(
            "Only need QR codes? No run is needed: type or paste the barcodes, then Make QR "
            "codes. A till reads the code at once; a phone reaches the page once the product has "
            "a GS1 link."
        ).classes("note")
        box = (
            ui.textarea(label="Barcodes", placeholder="One per line, or paste a column from Excel")
            .classes("w-full mt-3")
            .props("outlined autogrow")
        )
        buttons = ui.row().classes("items-center gap-3 mt-3")
        result = ui.column().classes("w-full gap-2 mt-3")

        def fill() -> None:
            if cfg.process_list is None:
                return
            try:
                barcodes = list_barcodes(cfg.process_list, root=DATA_ROOT)
            except ProcessListError as exc:
                theme.notify_warning(str(exc))
                return
            box.value = "\n".join(barcodes)
            theme.notify_ok(f"{len(barcodes)} barcode(s) from the product list.")

        async def go() -> None:
            barcodes = split_barcodes(box.value or "")
            if not barcodes:
                theme.notify_warning("Type or paste at least one barcode first.")
                return
            argv = runner.render_qr_argv(cid, barcodes)
            payload, outcome = await runner.run_json_off_the_loop(argv)
            result.clear()
            with result:
                _show(payload, outcome)

        with buttons:
            theme.action("Make QR codes", go)
            if cfg.process_list is not None:
                theme.quiet_action("Fill in every barcode on the product list", fill)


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
