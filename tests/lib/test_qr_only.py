"""Tests for lib/qr_only.py — QR files for barcodes, with no page, no GS1 link and no run.

Operator, 2026-12-11: the QR on the pack is read at the till as the barcode, so it is useful before
the product has a website. The QR holds ``id.gs1.org/01/{gtin14}``, which does not depend on a page
or on a GS1 link, so it can be drawn from the barcode alone. When the link is made later, the same
printed code starts leading phones to the page.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook

from lib.config import (
    ClientConfig,
    ExportConfig,
    GS1Config,
    ProcessListConfig,
    QRConfig,
    TemplateConfig,
    WordPressConfig,
)
from lib.input_layout import archive_path
from lib.qr import render_qr
from lib.qr_only import list_barcodes, make, qr_folder

EASY_GLOVE = "08713195002927"
NOVI_HOSE = "08713195002149"


def _cfg(qr: QRConfig | None = None) -> ClientConfig:
    return ClientConfig(
        client_id="acme",
        display_name="Acme BV",
        gs1=GS1Config(
            account_number_test="8712345000010",
            client_id_env_test="GS1_CID",
            client_secret_env_test="GS1_SEC",
            environment="test",
            digital_link_url_pattern="https://id.gs1.org/01/{gtin14}",
        ),
        export=ExportConfig(path="input/acme.xlsx"),
        wordpress=WordPressConfig(
            site_url="https://wp.test",
            username="bot",
            app_password_env="WP_PASS",
            post_type="page",
            default_language="nl",
            languages=["nl"],
        ),
        template=TemplateConfig(override_dir=None),
        qr=qr or QRConfig(formats=["svg", "png"]),
    )


@pytest.fixture(autouse=True)
def _in_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)


def test_files_land_in_the_folder_a_links_run_uses_named_by_gtin14() -> None:
    outcome = make(_cfg(), ["8713195002927"])

    assert qr_folder("acme") == Path("output") / "acme" / "qr"
    assert [made.gtin14 for made in outcome.made] == [EASY_GLOVE]
    assert outcome.made[0].files == (
        qr_folder("acme") / f"{EASY_GLOVE}.svg",
        qr_folder("acme") / f"{EASY_GLOVE}.png",
    )
    assert all(path.is_file() for path in outcome.made[0].files)
    assert outcome.refused == ()


def test_the_code_is_byte_identical_to_the_one_a_links_run_draws(tmp_path: Path) -> None:
    """Same address, same settings, same file — so a pack printed now needs no reprint later."""
    cfg = _cfg(QRConfig(formats=["svg"]))
    made = make(cfg, [EASY_GLOVE]).made[0].files[0]

    reference = render_qr(
        uri=f"https://id.gs1.org/01/{EASY_GLOVE}",
        output_dir=tmp_path / "reference",
        gtin=EASY_GLOVE,
        formats=["svg"],
        size_mm=20,
        ecc="M",
    )[0]
    assert made.read_bytes() == reference.read_bytes()


def test_a_bad_barcode_is_refused_and_the_rest_are_still_made() -> None:
    outcome = make(_cfg(), ["8713195002928", "8713195002149"])

    assert [made.gtin14 for made in outcome.made] == [NOVI_HOSE]
    assert [refused.barcode for refused in outcome.refused] == ["8713195002928"]
    assert "last digit should be 7" in outcome.refused[0].reason
    assert not (qr_folder("acme") / "08713195002928.svg").exists()


def test_the_same_barcode_twice_is_made_once_in_the_order_given() -> None:
    outcome = make(_cfg(), [NOVI_HOSE, "8713195002927", "8713195002149"])

    assert [made.gtin14 for made in outcome.made] == [NOVI_HOSE, EASY_GLOVE]


def test_a_client_without_a_qr_block_is_a_config_error() -> None:
    cfg = _cfg().model_copy(update={"qr": None})
    with pytest.raises(ValueError, match="qr"):
        make(cfg, [EASY_GLOVE])


def _list(path: Path, barcodes: list[object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.append(["Artikelnr.", "Barcode"])
    for n, barcode in enumerate(barcodes):
        sheet.append([n, barcode])
    book.save(path)


def test_the_list_is_read_in_its_own_order_blanks_skipped_duplicates_once() -> None:
    config = ProcessListConfig(path="input/acme/process-list.xlsx", gtin_column="Barcode")
    _list(Path(config.path), [8713195002149, None, "8713195002927", 8713195002149.0])

    assert list_barcodes(config) == [NOVI_HOSE, EASY_GLOVE]


def test_the_uploaded_list_is_preferred_to_the_saved_selection() -> None:
    """The saved selection holds only the products ticked for a run; a QR needs no run, so the
    whole list as it was uploaded is what "every product on the list" means."""
    config = ProcessListConfig(path="input/acme/process-list.xlsx", gtin_column="Barcode")
    _list(Path(config.path), [8713195002149])
    _list(archive_path(Path(config.path)), [8713195002149, 8713195002927])

    assert list_barcodes(config) == [NOVI_HOSE, EASY_GLOVE]


def test_the_list_is_found_under_a_given_root(tmp_path: Path) -> None:
    """The shell runs in the code folder; the list is in the data folder."""
    config = ProcessListConfig(path="input/acme/process-list.xlsx", gtin_column="Barcode")
    _list(tmp_path / "data" / config.path, [8713195002927])

    assert list_barcodes(config, root=tmp_path / "data") == [EASY_GLOVE]
