"""Make QR codes for barcodes — no page, no GS1 link and no run needed.

Usage:
    python -m scripts.render_qr [CLIENT_ID] --barcode 8713195002927 [8713195002149 ...] [--json]
    python -m scripts.render_qr [CLIENT_ID] --from-list [--json]

``CLIENT_ID`` may be omitted when ``clients.yml`` defines exactly one client.

The QR on a pack is read **at the till** as the barcode, so it is useful before the product has a
website. It holds ``id.gs1.org/01/{gtin14}``: a phone reaches a page only once that GTIN has a GS1
link, and gets GS1's *Not Found* until then. The same printed code starts working when the link is
made. See :mod:`lib.qr_only` for why this is a command of its own and not a fourth publish mode.

Writes local files and nothing else: no WordPress, no GS1, no ledger, no credentials. A barcode
already drawn is drawn again identically, so running this twice changes nothing.

``--from-list`` takes every barcode on the client's product list as uploaded — not only the ones
ticked for a run. A barcode that is not a barcode (letters, a wrong length, a wrong check digit) is
refused by name and the others are still made.

Emits: output/{client_id}/qr/{gtin14}.{svg,png,…} — the formats in the client's ``qr`` block.
Stdout with ``--json``: ``{"folder", "made": [{"gtin14", "files"}], "refused": [{"barcode",
"reason"}]}``. The summary is on stderr either way.
Exit codes:
    0  a QR for every barcode given
    1  at least one barcode refused, or the product list could not be read
    2  config/usage error (bad client id, no barcodes, no qr block, no product list configured)
"""

from __future__ import annotations

import argparse
import json
import sys

from lib.config import get_client
from lib.data_dir import enter_data_dir
from lib.env import load_env
from lib.errors import ConfigError, ProcessListError
from lib.qr_only import Outcome, list_barcodes, make, qr_folder

_EXIT_OK = 0
_EXIT_ERROR = 1
_EXIT_USAGE = 2

#: Said under every summary, because it is the one thing about these codes that surprises.
_WHAT_A_SCAN_DOES = (
    "A till reads these codes as the barcode. A phone reaches a page only once the barcode has "
    "a GS1 link; until then it shows GS1's 'Not Found'. The printed code stays the same when the "
    "link is made."
)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="render_qr",
        description="Make QR codes for barcodes. Writes local files only.",
    )
    parser.add_argument(
        "client_id",
        nargs="?",
        help="Key under clients: in clients.yml (optional when only one client is defined)",
    )
    parser.add_argument(
        "--barcode",
        nargs="+",
        action="extend",
        default=[],
        metavar="BARCODE",
        help="One or more barcodes (EAN-13 or GTIN-14)",
    )
    parser.add_argument(
        "--from-list",
        action="store_true",
        help="Every barcode on the client's product list, as uploaded",
    )
    parser.add_argument("--json", action="store_true", help="Print the result as JSON on stdout")
    return parser.parse_args(argv)


def _report(outcome: Outcome, folder: str) -> None:
    """The summary on stderr: what was made, what was refused and why, and what a scan does."""
    print(f"Made QR codes for {len(outcome.made)} barcode(s) → {folder}/", file=sys.stderr)
    for made in outcome.made:
        kinds = ", ".join(path.suffix.lstrip(".") for path in made.files)
        print(f"  {made.gtin14}  {kinds}", file=sys.stderr)
    if outcome.refused:
        print(f"Refused {len(outcome.refused)}:", file=sys.stderr)
        for refused in outcome.refused:
            print(f"  {refused.reason}", file=sys.stderr)
    print(_WHAT_A_SCAN_DOES, file=sys.stderr)


def _payload(outcome: Outcome, folder: str) -> dict[str, object]:
    return {
        "folder": folder,
        "made": [
            {"gtin14": made.gtin14, "files": [str(path) for path in made.files]}
            for made in outcome.made
        ],
        "refused": [
            {"barcode": refused.barcode, "reason": refused.reason} for refused in outcome.refused
        ],
    }


def main(argv: list[str] | None = None) -> int:
    """Entry point. Returns the process exit code."""
    args = _parse_args(argv)
    try:
        cfg = get_client(args.client_id)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return _EXIT_USAGE

    barcodes: list[str] = list(args.barcode)
    if args.from_list:
        if cfg.process_list is None:
            print(
                f"client {cfg.client_id!r} has no process_list block — there is no product list "
                f"to read barcodes from; name them with --barcode",
                file=sys.stderr,
            )
            return _EXIT_USAGE
        try:
            barcodes += list_barcodes(cfg.process_list)
        except ProcessListError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return _EXIT_ERROR
    if not barcodes:
        print("no barcodes given — name them with --barcode, or use --from-list", file=sys.stderr)
        return _EXIT_USAGE

    try:
        outcome = make(cfg, barcodes)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return _EXIT_USAGE

    folder = str(qr_folder(cfg.client_id))
    _report(outcome, folder)
    if args.json:
        print(json.dumps(_payload(outcome, folder), indent=2))
    return _EXIT_ERROR if outcome.refused else _EXIT_OK


if __name__ == "__main__":
    enter_data_dir()
    load_env()
    raise SystemExit(main())
