"""GTK 3 window. Optional: importing this module raises ImportError when
python3-gi / GTK 3 is missing, and the CLI falls back to the terminal.

No background process, no tray: the window shows one finished Report and
nothing keeps running after it closes.
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path
from typing import Optional

try:
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk  # noqa: E402
except Exception as exc:  # ImportError, ValueError (no GTK 3 typelib), broken gi
    raise ImportError(f"GTK 3 not available: {exc}") from exc

from .collect import Report
from .gui_model import GuiModel, banner_prefix, build_model

WIN_W, WIN_H, MIN_W = 600, 720, 520

C = {
    "bg": "#0e1528", "card": "#131d38", "border": "#2a3a63", "text": "#dbe6ff",
    "muted": "#8fa1c7", "blue": "#378add", "green": "#97c459", "green_bg": "#1c3209",
    "amber": "#fac775", "amber_bg": "#412402", "red": "#ff7b7b", "red_bg": "#45121a",
    "grey": "#a3adc2", "grey_bg": "#252f48",
}

CSS = f"""
window, .root {{ background-color: {C['bg']}; color: {C['text']};
  font-family: "DejaVu Sans", sans-serif; font-size: 10.5pt; }}
.title {{ font-size: 15pt; font-weight: bold; }}
.card {{ background-color: {C['card']}; border: 1px solid {C['border']};
  border-radius: 10px; padding: 12px; }}
.card-title {{ color: {C['muted']}; font-size: 9pt; }}
.card-value {{ font-size: 11pt; font-weight: bold; }}
.muted {{ color: {C['muted']}; }}
.mono {{ font-family: "DejaVu Sans Mono", monospace; font-size: 9.5pt; }}
.pill {{ border-radius: 14px; padding: 4px 14px; font-weight: bold; }}
.pill-ok {{ background-color: {C['green_bg']}; color: {C['green']}; }}
.pill-warn {{ background-color: {C['amber_bg']}; color: {C['amber']}; }}
.pill-problem {{ background-color: {C['red_bg']}; color: {C['red']}; }}
.pill-grey {{ background-color: {C['grey_bg']}; color: {C['grey']}; }}
.st-ok {{ color: {C['green']}; }}
.st-warn {{ color: {C['amber']}; }}
.st-problem {{ color: {C['red']}; }}
.st-grey {{ color: {C['grey']}; }}
.st-plain {{ color: {C['text']}; }}
.arrow {{ color: {C['blue']}; font-size: 13pt; }}
.banner {{ border-radius: 8px; padding: 8px 12px; }}
.banner-warn {{ background-color: {C['amber_bg']}; color: {C['amber']}; }}
.banner-problem {{ background-color: {C['red_bg']}; color: {C['red']}; }}
.banner-info {{ background-color: {C['card']}; color: {C['muted']}; border: 1px solid {C['border']}; }}
.hint {{ border: 1px dashed {C['blue']}; border-radius: 10px; padding: 10px 12px; }}
entry.code {{ background-color: {C['bg']}; color: {C['text']}; border: 1px solid {C['border']};
  font-family: "DejaVu Sans Mono", monospace; box-shadow: none; }}
button {{ background-image: none; background-color: {C['card']}; color: {C['text']};
  border: 1px solid {C['border']}; border-radius: 8px; padding: 4px 14px; box-shadow: none;
  text-shadow: none; }}
button:hover {{ background-color: {C['border']}; }}
button.primary {{ background-color: {C['blue']}; color: #ffffff; border-color: {C['blue']}; }}
scrolledwindow, viewport {{ background-color: {C['bg']}; border: none; }}
"""


def _hex(color: str):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _label(text: str, *classes: str, xalign: float = 0.0, wrap: bool = False,
           selectable: bool = False) -> Gtk.Label:
    lbl = Gtk.Label(label=text)
    lbl.set_xalign(xalign)
    if wrap:
        lbl.set_line_wrap(True)
        lbl.set_max_width_chars(60)
    lbl.set_selectable(selectable)
    if selectable:
        lbl.set_can_focus(False)  # mouse-selectable, but never auto-selected on open
    ctx = lbl.get_style_context()
    for c in classes:
        ctx.add_class(c)
    return lbl


def _box(orient: Gtk.Orientation, spacing: int, *classes: str) -> Gtk.Box:
    b = Gtk.Box(orientation=orient, spacing=spacing)
    for c in classes:
        b.get_style_context().add_class(c)
    return b


def _install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS.encode("utf-8"))
    screen = Gdk.Screen.get_default()
    if screen is not None:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


# ---------------------------------------------------------------- diagram

def _rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def _draw_diagram(area: Gtk.DrawingArea, cr, model: GuiModel) -> bool:
    w = area.get_allocated_width()
    h = area.get_allocated_height()
    box_w = min(190, (w - 120) / 2)
    box_h = 70
    y = (h - box_h) / 2

    def box(x, title, line1, line2):
        _rounded(cr, x, y, box_w, box_h, 10)
        cr.set_source_rgb(*_hex(C["card"]))
        cr.fill_preserve()
        cr.set_source_rgb(*_hex(C["blue"]))
        cr.set_line_width(1.5)
        cr.stroke()
        cr.select_font_face("DejaVu Sans", 0, 0)
        cr.set_font_size(10)
        cr.set_source_rgb(*_hex(C["muted"]))
        cr.move_to(x + 12, y + 20)
        cr.show_text(title)
        cr.set_font_size(12.5)
        cr.select_font_face("DejaVu Sans", 0, 1)
        cr.set_source_rgb(*_hex(C["text"]))
        cr.move_to(x + 12, y + 41)
        cr.show_text(_fit(cr, line1, box_w - 24))
        cr.select_font_face("DejaVu Sans", 0, 0)
        cr.set_font_size(9.5)
        cr.set_source_rgb(*_hex(C["muted"]))
        cr.move_to(x + 12, y + 58)
        cr.show_text(_fit(cr, line2, box_w - 24))

    left_x = 0
    right_x = w - box_w
    box(left_x, "☁ " + model.labels[0], model.cloud_name or "—", model.cloud_type)
    box(right_x, model.labels[1], model.computer_label, "")

    # arrows
    ax1, ax2 = left_x + box_w + 10, right_x - 10
    cr.set_source_rgb(*_hex(C["blue"]))
    cr.set_line_width(2)
    for dy, forward in ((-6, True), (6, False)):
        if not model.two_way and not forward:
            continue
        yy = h / 2 + (dy if model.two_way else 0)
        cr.move_to(ax1, yy)
        cr.line_to(ax2, yy)
        cr.stroke()
        tip = ax2 if forward else ax1
        sign = -1 if forward else 1
        cr.move_to(tip, yy)
        cr.line_to(tip + sign * 8, yy - 5)
        cr.line_to(tip + sign * 8, yy + 5)
        cr.close_path()
        cr.fill()
    cr.set_font_size(9.5)
    cr.select_font_face("DejaVu Sans", 0, 0)
    label = _fit(cr, model.arrow_label, ax2 - ax1)
    ext = cr.text_extents(label)
    cr.set_source_rgb(*_hex(C["muted"]))
    cr.move_to(ax1 + (ax2 - ax1 - ext.width) / 2, h / 2 - 16)
    cr.show_text(label)
    return False


def _fit(cr, text: str, max_w: float) -> str:
    if cr.text_extents(text).width <= max_w:
        return text
    while text and cr.text_extents(text + "…").width > max_w:
        text = text[:-1]
    return text + "…"


# ---------------------------------------------------------------- content

def build_content(model: GuiModel, on_close=None) -> Gtk.Widget:
    outer = _box(Gtk.Orientation.VERTICAL, 0, "root")
    root = _box(Gtk.Orientation.VERTICAL, 14)
    root.set_margin_top(18)
    root.set_margin_bottom(18)
    root.set_margin_start(20)
    root.set_margin_end(20)
    outer.pack_start(root, True, True, 0)

    # 1. title + status pill
    head = _box(Gtk.Orientation.HORIZONTAL, 10)
    head.pack_start(_label(model.title, "title"), True, True, 0)
    pill = _label(model.pill, "pill", f"pill-{model.state}", xalign=0.5)
    pill.set_valign(Gtk.Align.CENTER)
    head.pack_end(pill, False, False, 0)
    root.pack_start(head, False, False, 0)

    if model.steps:
        # not connected / rclone missing: no diagram, no table
        for b in model.banners:
            root.pack_start(_banner(b), False, False, 0)
        card = _box(Gtk.Orientation.VERTICAL, 8, "card")
        card.pack_start(_label(model.steps_title, "card-value"), False, False, 0)
        for i, step in enumerate(model.steps, 1):
            card.pack_start(_label(f"{i}. {step}", wrap=True, selectable=True), False, False, 0)
        root.pack_start(card, False, False, 0)
    else:
        # 2. diagram
        area = Gtk.DrawingArea()
        area.set_size_request(-1, 110)
        area.connect("draw", _draw_diagram, model)
        root.pack_start(area, False, False, 0)

        # 3. table of pairs
        card = _box(Gtk.Orientation.VERTICAL, 6, "card")
        grid = Gtk.Grid(column_spacing=14, row_spacing=6)
        grid.attach(_label(model.labels[0], "card-title"), 0, 0, 1, 1)
        grid.attach(_label(model.labels[1], "card-title"), 2, 0, 1, 1)
        for r_i, row in enumerate(model.rows, 1):
            grid.attach(_label(row.cloud, "mono"), 0, r_i, 1, 1)
            grid.attach(_label(row.arrow, "mono", "arrow", xalign=0.5), 1, r_i, 1, 1)
            local = _label(row.local, "mono")
            local.set_hexpand(True)
            grid.attach(local, 2, r_i, 1, 1)
            grid.attach(_label(row.mark, "mono", f"st-{row.state}", xalign=1.0), 3, r_i, 1, 1)
        card.pack_start(grid, False, False, 0)
        root.pack_start(card, False, False, 0)

        # 4. info cards
        cards = _box(Gtk.Orientation.HORIZONTAL, 12)
        cards.set_homogeneous(True)
        for title, value, state in ((model.timer_title, model.timer_value, "plain"),
                                    (model.last_title, model.last_value, model.last_state)):
            c = _box(Gtk.Orientation.VERTICAL, 4, "card")
            c.pack_start(_label(title, "card-title"), False, False, 0)
            c.pack_start(_label(value, "card-value", f"st-{state}", wrap=True), False, False, 0)
            cards.pack_start(c, True, True, 0)
        root.pack_start(cards, False, False, 0)

        # 5. banners
        for b in model.banners:
            root.pack_start(_banner(b), False, False, 0)

    # 6. hint box
    hint = _box(Gtk.Orientation.VERTICAL, 8, "hint")
    hint.pack_start(_label(model.hint, wrap=True), False, False, 0)
    row = _box(Gtk.Orientation.HORIZONTAL, 8)
    entry = Gtk.Entry()
    entry.set_text(model.command)
    entry.set_editable(False)
    entry.get_style_context().add_class("code")
    row.pack_start(entry, True, True, 0)
    copy_btn = Gtk.Button(label=model.copy_label)

    def on_copy(btn):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(model.command, -1)
        btn.set_label(model.copied_label)
        GLib.timeout_add(1500, lambda: (btn.set_label(model.copy_label), False)[1])

    copy_btn.connect("clicked", on_copy)
    row.pack_start(copy_btn, False, False, 0)
    hint.pack_start(row, False, False, 0)
    root.pack_start(hint, False, False, 0)

    # 7. close
    bottom = _box(Gtk.Orientation.HORIZONTAL, 8)
    bottom.pack_start(_label(model.read_only_note, "muted", wrap=True), True, True, 0)
    close = Gtk.Button(label=model.close_label)
    close.get_style_context().add_class("primary")
    if on_close is not None:
        close.connect("clicked", lambda *_: on_close())
    bottom.pack_end(close, False, False, 0)
    root.pack_start(bottom, False, False, 0)
    return outer


def _banner(b) -> Gtk.Widget:
    box = _box(Gtk.Orientation.VERTICAL, 3, "banner", f"banner-{b.state}")
    box.pack_start(_label(f"{banner_prefix(b.state)} {b.text}", wrap=True), False, False, 0)
    for d in b.details:
        box.pack_start(_label("   " + d, "mono", wrap=True, selectable=True), False, False, 0)
    if b.fix:
        box.pack_start(_label("→ " + b.fix, wrap=True, selectable=True), False, False, 0)
    return box


def _icon_path() -> Optional[str]:
    here = Path(__file__).resolve().parent
    for cand in (here.parent.parent / "assets/icon/rclone-report-256.png",
                 Path("/usr/share/icons/hicolor/256x256/apps/rclone-report.png")):
        if cand.is_file():
            return str(cand)
    return None


def build_window(model: GuiModel) -> Gtk.Window:
    if GLib.get_prgname() != "rclone-report":
        GLib.set_prgname("rclone-report")
    if GLib.get_application_name() != "Rclone report":
        GLib.set_application_name("Rclone report")
    _install_css()
    win = Gtk.Window(title=model.window_title)
    win.set_default_size(WIN_W, WIN_H)
    win.set_size_request(MIN_W, 400)
    icon_theme = Gtk.IconTheme.get_default()
    if icon_theme is not None and icon_theme.has_icon("rclone-report"):
        win.set_icon_name("rclone-report")
    elif _icon_path():
        win.set_icon_from_file(_icon_path())
    scroller = Gtk.ScrolledWindow()
    scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroller.add(build_content(model, on_close=win.destroy))
    win.add(scroller)
    win.connect("destroy", lambda *_: Gtk.main_quit() if Gtk.main_level() > 0 else None)
    return win


def display_available() -> bool:
    """True if GTK can open a display (False on servers / SSH without X)."""
    try:
        res = Gtk.init_check(sys.argv[:1])
    except Exception:  # noqa: BLE001
        return False
    return bool(res[0] if isinstance(res, tuple) else res)


def run(report: Report, lang: str) -> int:
    model = build_model(report, lang, home=str(Path.home()))
    win = build_window(model)
    win.show_all()
    Gtk.main()
    return report.exit_code


def snapshot(model: GuiModel, path: str, width: int = WIN_W) -> None:
    """Render the window content off-screen into a PNG (for tests/README)."""
    _install_css()
    off = Gtk.OffscreenWindow()
    content = build_content(model)
    content.set_size_request(width, -1)
    off.add(content)
    off.show_all()
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)
    pixbuf = off.get_pixbuf()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    pixbuf.savev(path, "png", [], [])
    off.destroy()
