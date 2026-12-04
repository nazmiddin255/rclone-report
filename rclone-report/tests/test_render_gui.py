"""GTK smoke test. Skipped when python3-gi is not importable (e.g. a
conda Python); CI runs it under xvfb-run with the system Python."""

import os

import pytest

gi = pytest.importorskip("gi")

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("no display (use xvfb-run)", allow_module_level=True)

from rclone_report import render_gui  # noqa: E402
from rclone_report.collect import collect  # noqa: E402
from rclone_report.gui_model import build_model  # noqa: E402

from scenarios import SCENARIOS  # noqa: E402


@pytest.mark.parametrize("name", ["all_good_5_pairs", "timer_missing", "safety_abort", "no_config"])
def test_window_builds_and_snapshots(fs, tmp_path, name):
    SCENARIOS[name](fs)
    m = build_model(collect(fs.host()), "uz", home=str(fs.home))
    win = render_gui.build_window(m)
    win.destroy()
    out = tmp_path / "shot.png"
    render_gui.snapshot(m, str(out))
    assert out.stat().st_size > 1000


def test_uzbek_letters_have_glyphs():
    from gi.repository import Gtk
    label = Gtk.Label(label="ş ç ö ğ Ş Ç Ö Ğ")
    assert label.get_layout().get_unknown_glyphs_count() == 0
