"""QR files for barcodes alone — no page, no GS1 link, no run.

Operator, 2026-12-11: the QR on a pack is read **at the till** as the barcode, so it is useful
before the product has a website. What the code holds is the client's Digital Link address,
``https://id.gs1.org/01/{gtin14}``, built from the barcode and nothing else. It does not depend on a
page or on a GS1 link record. Until the GTIN has a link, a phone that scans it gets GS1's *Not
Found*. Once a link is written, the **same printed code** leads to the page, so a pack printed now
needs no reprint.

So this is not a fourth publish mode, and it deliberately has none of their machinery — no plan, no
gates, no dry run, no ledger, no credentials. It writes local files and nothing else, and a file
written by mistake is deleted. The files go where a ``links`` run puts its own, named the same way,
and are byte-identical to them (:mod:`lib.qr` is deterministic): one folder, one name per product,
whichever path drew it.

Whose barcode it is, is not checked. GS1 decides that when a link is written, and only then does
it matter (see :mod:`lib.gtin`).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from lib.config import ClientConfig, ProcessListConfig
from lib.gtin import InvalidBarcode, to_gtin14
from lib.input_layout import archive_path
from lib.process_list import read_process_list
from lib.qr import render_qr


@dataclass(frozen=True)
class Made:
    """One barcode's QR files, in the order of the client's ``qr.formats``."""

    gtin14: str
    files: tuple[Path, ...]


@dataclass(frozen=True)
class Refused:
    """A barcode no QR was made for, as it was given, and why — in words for the operator."""

    barcode: str
    reason: str


@dataclass(frozen=True)
class Outcome:
    made: tuple[Made, ...]
    refused: tuple[Refused, ...]


def qr_folder(client_id: str) -> Path:
    """Where every QR for this client goes — the folder a ``links`` run writes too."""
    return Path("output") / client_id / "qr"


def make(cfg: ClientConfig, barcodes: Sequence[str]) -> Outcome:
    """Draw the QR for each barcode; refuse the ones that are not barcodes and go on with the rest.

    The same barcode given twice (as 13 digits and as 14, say) is drawn once, in first-seen order.

    Raises:
        ValueError: The client has no ``qr`` block, so there are no sizes to draw at.
    """
    if cfg.qr is None:
        raise ValueError(f"client {cfg.client_id!r} has no qr block in clients.yml")
    made: list[Made] = []
    refused: list[Refused] = []
    seen: set[str] = set()
    for barcode in barcodes:
        try:
            gtin14 = to_gtin14(barcode)
        except InvalidBarcode as exc:
            refused.append(Refused(barcode=barcode, reason=str(exc)))
            continue
        if gtin14 in seen:
            continue
        seen.add(gtin14)
        try:
            files = render_qr(
                uri=cfg.gs1.digital_link_url_pattern.format(gtin14=gtin14),
                output_dir=qr_folder(cfg.client_id),
                gtin=gtin14,
                formats=cfg.qr.formats,
                size_mm=cfg.qr.size_mm,
                ecc=cfg.qr.error_correction,
                dpi=cfg.qr.dpi,
            )
        except OSError as exc:
            refused.append(Refused(barcode=barcode, reason=f"could not write the file: {exc}"))
            continue
        made.append(Made(gtin14=gtin14, files=tuple(files)))
    return Outcome(made=tuple(made), refused=tuple(refused))


def list_barcodes(config: ProcessListConfig, root: Path = Path()) -> list[str]:
    """Every barcode on the client's product list, as GTIN-14, in the list's own order, once each.

    The list **as it was uploaded**, when there is one, rather than the saved selection: that holds
    only the products ticked for a run, and a QR needs no run. Paths in ``clients.yml`` are relative
    to the data folder; ``root`` is that folder for a caller not running in it (the shell).

    Raises:
        ProcessListError: The list cannot be read, or has no column of the configured name.
    """
    control = root / config.path
    upload = archive_path(control)
    source = upload if upload.is_file() else control
    sheet = read_process_list(ProcessListConfig(path=str(source), gtin_column=config.gtin_column))
    ordered = (sheet.gtin14_at(index) for index in range(len(sheet.rows)))
    return list(dict.fromkeys(gtin for gtin in ordered if gtin is not None))
