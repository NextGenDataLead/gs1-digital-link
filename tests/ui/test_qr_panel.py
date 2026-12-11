"""Tests for ui/qr_panel.py and its command — the Data screen's QR codes only choice.

The section runs ``scripts.render_qr`` through the runner like every other button. What is worth
pinning: what the box accepts as separate barcodes, and that the command it builds is the
local-files-only one and never a publish.
"""

from __future__ import annotations

import pytest

pytest.importorskip("nicegui", reason="the ui extra is not installed here")

from scripts import render_qr  # noqa: E402
from ui import qr_panel, runner  # noqa: E402


def test_a_column_pasted_from_excel_is_one_barcode_per_line() -> None:
    assert qr_panel.split_barcodes("8713195002927\r\n8713195002149\n\n") == [
        "8713195002927",
        "8713195002149",
    ]


def test_spaces_commas_and_semicolons_separate_too() -> None:
    assert qr_panel.split_barcodes(" 1, 2;3  4\t5 ") == ["1", "2", "3", "4", "5"]


def test_anything_else_stays_in_the_barcode_so_the_command_can_refuse_it_by_name() -> None:
    assert qr_panel.split_barcodes("8713-195002927 87131950O2927") == [
        "8713-195002927",
        "87131950O2927",
    ]


def test_the_command_is_render_qr_with_json_and_the_barcodes() -> None:
    assert runner.render_qr_argv("noviplast", ["8713195002927", "8713195002149"]) == [
        "-m",
        "scripts.render_qr",
        "noviplast",
        "--json",
        "--barcode=8713195002927",
        "--barcode=8713195002149",
    ]


def test_no_client_id_is_left_to_the_command_to_default() -> None:
    assert runner.render_qr_argv(None, ["8713195002927"])[:3] == [
        "-m",
        "scripts.render_qr",
        "--json",
    ]


def test_no_barcodes_is_refused_before_anything_runs() -> None:
    with pytest.raises(ValueError, match="no barcodes"):
        runner.render_qr_argv("noviplast", [])


@pytest.mark.parametrize("pasted", ["--from-list", "--f", "-x", "--", "--help"])
def test_a_pasted_token_that_looks_like_an_option_stays_a_barcode(pasted: str) -> None:
    """Bare, ``--from-list`` would add the whole product list and ``-x`` would fail the batch."""
    argv = runner.render_qr_argv("noviplast", ["8713195002927", pasted])

    args = render_qr._parse_args(argv[2:])

    assert args.barcode == ["8713195002927", pasted]
    assert args.from_list is False


def test_the_links_pointer_names_how_many_and_says_the_ticks_are_kept() -> None:
    one = qr_panel.offer_text(1)
    three = qr_panel.offer_text(3)

    assert one.startswith("1 ticked product has no page online yet")
    assert three.startswith("3 ticked products have no page online yet")
    assert "QR codes only" in three
    assert "All your ticks are kept" in three
    assert "untick" in three
    assert "till" in three
    assert qr_panel.offer_label() == "Switch to QR codes only"


def test_ticked_then_typed_each_once_in_that_order() -> None:
    assert qr_panel.combined(["A", "B"], ["C", "A", "C"]) == ["A", "B", "C"]
    assert qr_panel.combined([], []) == []


def test_step_4_says_nothing_is_published_and_the_till_reads_it_now() -> None:
    assert "no run" in qr_panel.LABEL
    assert "nothing published" in qr_panel.LABEL
    assert qr_panel.NOTE.startswith("No run and nothing published")
    assert "till" in qr_panel.NOTE
