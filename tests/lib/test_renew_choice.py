"""Tests for the Content screen's renewal choice, kept beside the batch (``lib.renew_choice``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from lib import renew_choice
from lib.renew_choice import Renewal

if TYPE_CHECKING:
    from pathlib import Path


def _selection(tmp_path: Path, content: bytes = b"batch one") -> Path:
    path = tmp_path / "selections.xlsx"
    path.write_bytes(content)
    return path


def test_a_choice_reads_back_as_it_was_saved(tmp_path: Path) -> None:
    selection = _selection(tmp_path)
    choice = Renewal(gtins=("08713195006109", "08713195006116"), specs=True, copy=False)

    renew_choice.write(selection, choice)

    assert renew_choice.read(selection) == choice


def test_a_choice_saved_for_another_selection_is_not_this_batchs(tmp_path: Path) -> None:
    """A selection saved again since cannot borrow the old batch's renewal."""
    selection = _selection(tmp_path)
    renew_choice.write(selection, Renewal(gtins=("08713195006109",), specs=True, copy=True))

    selection.write_bytes(b"batch two")

    assert renew_choice.read(selection) is None


def test_no_file_and_a_broken_file_both_read_as_no_choice(tmp_path: Path) -> None:
    selection = _selection(tmp_path)
    assert renew_choice.read(selection) is None

    renew_choice.path_for(selection).write_text("{not json", encoding="utf-8")

    assert renew_choice.read(selection) is None


def test_the_parts_are_named_in_a_fixed_order() -> None:
    assert Renewal(gtins=("1",), specs=True, copy=True).parts == ("specs", "copy")
    assert Renewal(gtins=("1",), specs=False, copy=True).parts == ("copy",)
    assert Renewal(gtins=("1",), specs=False, copy=False).parts == ()


def test_a_choice_with_nothing_to_renew_is_not_written(tmp_path: Path) -> None:
    """Saving 'renew nothing for nobody' would leave a file that means no choice was made."""
    selection = _selection(tmp_path)
    renew_choice.write(selection, Renewal(gtins=("1",), specs=True, copy=False))

    renew_choice.write(selection, Renewal(gtins=(), specs=True, copy=False))

    assert renew_choice.read(selection) is None
    assert not renew_choice.path_for(selection).exists()


def test_a_choice_of_no_parts_clears_the_file(tmp_path: Path) -> None:
    selection = _selection(tmp_path)
    renew_choice.write(selection, Renewal(gtins=("1",), specs=True, copy=False))

    renew_choice.write(selection, Renewal(gtins=("1",), specs=False, copy=False))

    assert renew_choice.read(selection) is None
