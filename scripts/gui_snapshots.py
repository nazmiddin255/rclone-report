#!/usr/bin/python3
"""GUI smoke test + screenshots, using FAKE machines only.

Run with the system Python that has python3-gi:
    /usr/bin/python3 scripts/gui_snapshots.py
Builds the window for every test scenario off-screen (nothing appears on the
screen), checks that the Uzbek letters ş ç ö ğ render with a real font, and
saves screenshots of the main states to assets/screenshots/.
"""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from rclone_report import render_gui  # noqa: E402  (raises ImportError without GTK)
from rclone_report.collect import collect  # noqa: E402
from rclone_report.gui_model import build_model  # noqa: E402
from conftest import FakeSystem  # noqa: E402
from scenarios import SCENARIOS  # noqa: E402
SECRETS = ["SECRET123", "TOKEN123", "REFRESH123", "1234-abc", "KEY123", "PASS123"]

import html  # noqa: E402

import cairo  # noqa: E402
import gi  # noqa: E402

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Pango, PangoCairo  # noqa: E402
from rclone_report.cli import main as cli_main  # noqa: E402
from scenarios import FakeOut  # noqa: E402

SHOTS = {
    "all_good_5_pairs": "gui-connected",
    "first_resync_missing": "gui-partial",
    "safety_abort": "gui-problem",
    "no_config": "gui-not-connected",
}


def model_for(name, lang):
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        fs = FakeSystem(Path(tmp))
        SCENARIOS[name](fs)
        return build_model(collect(fs.host()), lang, home=str(fs.home))


def terminal_text(name, lang):
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        fs = FakeSystem(Path(tmp))
        SCENARIOS[name](fs)
        out, err = FakeOut(), FakeOut()
        cli_main(["--lang", lang], host=fs.host(), stdout=out, stderr=err,
                 environ={"LANG": "en_US.UTF-8", "COLUMNS": "80"})
        return out.getvalue()


def terminal_shot(text, path):
    """Draw terminal output as a PNG (dark theme, a few colours)."""
    markup = html.escape(text.rstrip("\n"))
    for word, color in (("✔", "#97c459"), ("⇄", "#378add"), ("⚠", "#fac775"),
                        ("✘", "#ff7b7b"), ("RCLONE REPORT", "#ffffff")):
        markup = markup.replace(word, f'<span foreground="{color}" weight="bold">{word}</span>')
    markup = markup.replace(": OK ", ': <span foreground="#97c459" weight="bold">OK</span> ')
    pad, w = 24, 0
    probe = cairo.ImageSurface(cairo.FORMAT_ARGB32, 10, 10)
    layout = PangoCairo.create_layout(cairo.Context(probe))
    layout.set_font_description(Pango.FontDescription("DejaVu Sans Mono 11"))
    layout.set_markup(markup, -1)
    _, logical = layout.get_pixel_extents()
    w, h = logical.width + 2 * pad, logical.height + 2 * pad + 28
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(surf)
    cr.set_source_rgb(0x0e / 255, 0x15 / 255, 0x28 / 255)
    cr.paint()
    cr.set_source_rgb(0x13 / 255, 0x1d / 255, 0x38 / 255)
    cr.rectangle(0, 0, w, 28)
    cr.fill()
    for i, col in enumerate(((1, .37, .34), (1, .74, .18), (.16, .79, .25))):
        cr.set_source_rgb(*col)
        cr.arc(16 + i * 20, 14, 6, 0, 6.3)
        cr.fill()
    cr.move_to(pad, 28 + pad)
    cr.set_source_rgb(0xdb / 255, 0xe6 / 255, 0xff / 255)
    layout2 = PangoCairo.create_layout(cr)
    layout2.set_font_description(Pango.FontDescription("DejaVu Sans Mono 11"))
    layout2.set_markup(markup, -1)
    PangoCairo.show_layout(cr, layout2)
    surf.write_to_png(path)


def check_uzbek_glyphs():
    label = Gtk.Label(label="ş ç ö ğ Ş Ç Ö Ğ")
    layout = label.get_layout()
    missing = layout.get_unknown_glyphs_count()
    assert missing == 0, f"{missing} Uzbek letters have no glyph"


def main():
    render_gui._install_css()
    check_uzbek_glyphs()
    count = 0
    for name in SCENARIOS:
        for lang in ("uz", "en"):
            m = model_for(name, lang)
            for s in SECRETS:
                assert s not in m.all_text(), (name, s)
            render_gui.build_content(m)            # builds without exceptions
            w = render_gui.build_window(m)         # full window, never shown
            w.destroy()
            count += 1
    out = ROOT / "assets" / "screenshots"
    for name, fname in SHOTS.items():
        for lang in ("uz", "en"):
            render_gui.snapshot(model_for(name, lang), str(out / f"{fname}-{lang}.png"))
    for lang in ("uz", "en"):
        terminal_shot(terminal_text("all_good_5_pairs", lang), str(out / f"terminal-{lang}.png"))
    try:
        (ROOT / "build").rmdir()
    except OSError:
        pass
    print(f"GUI smoke OK: {count} windows built; Uzbek glyphs OK; screenshots in {out}")


if __name__ == "__main__":
    main()
