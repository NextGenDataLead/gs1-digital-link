"""Step 4's choice belongs to one batch: a new product list starts the next one with none.

The run type is saved with the selection and shown again on a restart, which is right for the
batch it was saved with. Carried over to a *new* list, it was a links-only choice waiting under a
batch meant for both. Needs NiceGUI only for the module import.
"""

from __future__ import annotations

import pytest

pytest.importorskip("nicegui", reason="the ui extra is not installed here")

from lib.gates import Mode  # noqa: E402
from ui.pages.data import _forgets_mode, _Mode  # noqa: E402


@pytest.mark.parametrize("which", ["list", "cleared"])
def test_a_new_list_or_a_cleared_batch_forgets_the_run_type(which: str) -> None:
    assert _forgets_mode(which)


@pytest.mark.parametrize("which", ["export", ""])
def test_a_new_export_or_a_redraw_keeps_the_run_type(which: str) -> None:
    """A new export re-checks the same batch; the first draw must keep what was saved."""
    assert not _forgets_mode(which)


# --- QR codes only: held beside the run type, never in it --------------------------


@pytest.mark.parametrize("saved", [None, *Mode])
def test_qr_codes_only_leaves_the_run_type_as_it_was(saved: Mode | None) -> None:
    """The run type is what the saved batch says; a QR job must not replace it."""
    mode = _Mode(value=saved, seeded=True)

    mode.pick_qr()

    assert mode.qr
    assert mode.value is saved


def test_the_run_type_is_never_the_qr_choice() -> None:
    """Every value it can hold is one of lib.gates' three — what Publish and gate 0 read."""
    mode = _Mode()
    mode.pick_qr()

    assert mode.value is None or isinstance(mode.value, Mode)
    assert {m.value for m in Mode} == {"both", "links", "pages"}


def test_picking_a_run_type_ends_qr_codes_only() -> None:
    mode = _Mode()
    mode.pick_qr()

    mode.pick(Mode.LINKS)

    assert not mode.qr
    assert mode.value is Mode.LINKS


def test_a_new_batch_forgets_both() -> None:
    mode = _Mode(value=Mode.BOTH)
    mode.pick_qr()

    mode.forget()

    assert mode.value is None
    assert not mode.qr
