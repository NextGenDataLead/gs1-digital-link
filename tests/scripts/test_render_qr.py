"""Tests for scripts/render_qr.py — the QR-only command: barcodes in, QR files out, nothing else.

``main()`` is called directly, as everywhere in this suite; ``get_client`` is replaced so no
``clients.yml`` is read, and the cwd is a temp folder so nothing lands in the real ``output/``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from openpyxl import Workbook

from lib.config import ClientConfig, ProcessListConfig, QRConfig
from scripts import render_qr
from tests.lib.test_qr_only import EASY_GLOVE, NOVI_HOSE, _cfg


@pytest.fixture(autouse=True)
def _in_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)


def _use(monkeypatch: pytest.MonkeyPatch, cfg: ClientConfig) -> None:
    monkeypatch.setattr(render_qr, "get_client", lambda _cid: cfg)


def test_barcodes_in_qr_files_out_exit_0(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _use(monkeypatch, _cfg())

    code = render_qr.main(["--barcode", "8713195002927", "8713195002149", "--json"])

    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["folder"] == str(Path("output") / "acme" / "qr")
    assert [made["gtin14"] for made in payload["made"]] == [EASY_GLOVE, NOVI_HOSE]
    assert payload["made"][0]["files"] == [
        str(Path("output") / "acme" / "qr" / f"{EASY_GLOVE}.svg"),
        str(Path("output") / "acme" / "qr" / f"{EASY_GLOVE}.png"),
    ]
    assert payload["refused"] == []
    assert (Path("output") / "acme" / "qr" / f"{NOVI_HOSE}.png").is_file()


def test_a_refused_barcode_is_exit_1_and_named_on_stderr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _use(monkeypatch, _cfg())

    code = render_qr.main(["--barcode", "8713195002928", "8713195002149"])

    err = capsys.readouterr().err
    assert code == 1
    assert "8713195002928" in err
    assert "last digit should be 7" in err
    assert (Path("output") / "acme" / "qr" / f"{NOVI_HOSE}.svg").is_file()


def test_the_summary_says_what_a_till_and_a_phone_will_do(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _use(monkeypatch, _cfg())

    render_qr.main(["--barcode", "8713195002927"])

    err = capsys.readouterr().err
    assert "till" in err
    assert "Not Found" in err


def test_no_barcodes_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _use(monkeypatch, _cfg())

    assert render_qr.main([]) == 2
    assert "no barcodes" in capsys.readouterr().err


def test_no_qr_block_is_a_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _use(monkeypatch, _cfg().model_copy(update={"qr": None}))

    assert render_qr.main(["--barcode", "8713195002927"]) == 2


def test_from_list_reads_every_barcode_on_the_product_list(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = ProcessListConfig(path="input/acme/process-list.xlsx", gtin_column="Barcode")
    Path(config.path).parent.mkdir(parents=True)
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.append(["Barcode"])
    sheet.append([8713195002927])
    sheet.append([8713195002149])
    book.save(config.path)
    _use(monkeypatch, _cfg(QRConfig(formats=["svg"])).model_copy(update={"process_list": config}))

    code = render_qr.main(["--from-list", "--json"])

    assert code == 0
    made = json.loads(capsys.readouterr().out)["made"]
    assert [entry["gtin14"] for entry in made] == [EASY_GLOVE, NOVI_HOSE]


def test_from_list_without_a_list_configured_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _use(monkeypatch, _cfg())

    assert render_qr.main(["--from-list"]) == 2


def test_an_unreadable_list_is_exit_1(monkeypatch: pytest.MonkeyPatch) -> None:
    config = ProcessListConfig(path="input/acme/missing.xlsx", gtin_column="Barcode")
    _use(monkeypatch, _cfg().model_copy(update={"process_list": config}))

    assert render_qr.main(["--from-list"]) == 1
