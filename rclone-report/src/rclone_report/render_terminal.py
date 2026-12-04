"""Terminal renderer: Report -> text drawing. Pure function, no I/O."""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from .collect import (
    STATUS_NOT_CONNECTED,
    STATUS_OK,
    STATUS_PROBLEM,
    STATUS_WARN,
    Issue,
    Job,
    PairInfo,
    Report,
)
from .i18n import RCLONE_DRIVE_DOCS, RCLONE_INSTALL_URL, t

MIN_WIDTH = 60
MAX_WIDTH = 110

UNICODE = {
    "both": "⇄", "to_local": "→", "to_remote": "←", "mount": "→", "remote_to_remote": "→",
    "ok": "✔", "bad": "✘", "warn": "⚠", "unknown": "?", "info": "ℹ", "neutral": "·",
    "tee": "├", "last": "└", "dot": "·", "ell": "…", "bullet": "•", "fix": "→",
}
ASCII = {
    "both": "<==>", "to_local": "-->", "to_remote": "<--", "mount": "-->", "remote_to_remote": "-->",
    "ok": "OK", "bad": "X", "warn": "!", "unknown": "?", "info": "i", "neutral": "-",
    "tee": "|-", "last": "`-", "dot": "-", "ell": "...", "bullet": "*", "fix": "->",
}

_COLORS = {
    "green": "32", "amber": "33", "red": "31", "grey": "90", "bold": "1", "dim": "2",
    "blue": "34",
}
STATUS_COLOR = {
    STATUS_OK: "green", STATUS_WARN: "amber", STATUS_PROBLEM: "red", STATUS_NOT_CONNECTED: "grey",
}
STATUS_TEXT_KEY = {
    STATUS_OK: "status_ok", STATUS_WARN: "status_warn", STATUS_PROBLEM: "status_problem",
    STATUS_NOT_CONNECTED: "status_not_connected",
}


@dataclass
class Style:
    lang: str = "en"
    color: bool = False
    ascii: bool = False
    width: int = 80
    home: str = ""
    today: Optional[str] = None  # "YYYY-MM-DD"; defaults to the real date

    @property
    def sym(self) -> Dict[str, str]:
        return ASCII if self.ascii else UNICODE

    def c(self, text: str, color: str) -> str:
        if not self.color or not text:
            return text
        return f"\x1b[{_COLORS[color]}m{text}\x1b[0m"

    def tr(self, key: str, **kw: object) -> str:
        text = t(key, self.lang, **kw)
        if self.ascii:
            text = text.replace("…", "...").replace("·", "-")
        return text


# ---------------------------------------------------------------- helpers

def tilde(path: str, home: str) -> str:
    if home and (path == home or path.startswith(home.rstrip("/") + "/")):
        return "~" + path[len(home.rstrip("/")):]
    return path


def shorten(path: str, limit: int, ell: str) -> str:
    """Shorten from the left on '/' boundaries; never cut mid-name if avoidable."""
    if len(path) <= limit:
        return path
    parts = path.split("/")
    for i in range(1, len(parts)):
        candidate = ell + "/" + "/".join(parts[i:])
        if len(candidate) <= limit:
            return candidate
    tail = parts[-1]
    keep = max(1, limit - len(ell))
    return ell + tail[-keep:]


def fmt_interval(seconds: Optional[int], st: Style) -> str:
    if not seconds:
        return ""
    if seconds == 86400:
        return st.tr("interval_one_day")
    if seconds % 86400 == 0:
        return st.tr("interval_day", n=seconds // 86400)
    if seconds % 3600 == 0:
        return st.tr("interval_hour", n=seconds // 3600)
    if seconds >= 60:
        return st.tr("interval_min", n=round(seconds / 60))
    return f"{seconds} s"


def fmt_when(stamp: Optional[str], st: Style) -> str:
    if not stamp:
        return st.tr("unknown")
    date, _, time = stamp.partition(" ")
    today = st.today or _dt.date.today().isoformat()
    return time if date == today else f"{date[5:]} {time}"


def pair_mark(p: PairInfo, st: Style) -> Tuple[str, str]:
    s = st.sym
    if p.method == "mount":
        return (s["ok"], "green") if p.mounted_now else (s["neutral"], "grey")
    if p.local_exists is False or p.remote_exists is False:
        return s["bad"], "red"
    if p.method == "bisync" and p.first_sync_done is False:
        return s["warn"], "amber"
    if p.ok is None:
        return s["unknown"], "grey"
    return s["ok"], "green"


def _remote_label(name: str, report: Report, st: Style) -> str:
    r = next((x for x in report.remotes if x.name == name), None)
    if r is None:
        return f"{name} ({st.tr('unknown')})"
    extra: List[str] = [r.type_name]
    if r.type == "drive" and r.own_client_id is not None:
        extra.append(st.tr("own_client_id_short") if r.own_client_id else st.tr("shared_client_id_short"))
    if r.wraps:
        extra.append(st.tr("wraps", target=", ".join(r.wraps)))
    return f"{name} ({', '.join(extra)})"


# ---------------------------------------------------------------- sections

def _header(report: Report, st: Style) -> List[str]:
    title = "RCLONE REPORT"
    right = f"rclone {report.rclone_version} {st.sym['dot']} Linux" if report.rclone_version else "Linux"
    gap = max(2, st.width - 2 - len(title) - len(right))
    status = report.status
    status_line = (f" {st.tr('status_label')}: "
                   + st.c(st.c(status, STATUS_COLOR[status]), "bold")
                   + f"  ({st.tr(STATUS_TEXT_KEY[status])})")
    return [" " + st.c(title, "bold") + " " * gap + right, status_line, ""]


def _pairs_table(report: Report, st: Style) -> List[str]:
    s = st.sym
    groups: Dict[str, List[PairInfo]] = {}
    for r in report.remotes:
        groups[r.name] = []
    for j in report.jobs:
        for p in j.pairs:
            groups.setdefault(p.remote, []).append(p)
    if not groups:
        return []

    arrow_w = max(len(s[k]) for k in ("both", "to_local", "to_remote", "mount"))
    mark_w = max(len(s[k]) for k in ("ok", "bad", "warn", "unknown"))
    branch_w = len(s["tee"])
    all_pairs = [p for ps in groups.values() for p in ps]

    def local_text(p: PairInfo) -> str:
        return p.local_path if p.local_is_remote else tilde(p.local_path, st.home)

    max_c = max([len(p.remote_path or "/") for p in all_pairs] + [len(st.tr("col_cloud")) - 3])
    max_l = max([len(local_text(p)) for p in all_pairs] + [len(st.tr("col_computer"))])
    fixed = 2 + branch_w + 1 + 2 + arrow_w + 2 + 2 + mark_w
    avail = max(20, st.width - fixed)
    if max_c + max_l <= avail:
        cw, lw = max_c, max_l
    else:
        cw = min(max_c, max(avail // 2, avail - max_l))
        lw = max(8, avail - cw)

    lines: List[str] = []
    head_pad = 2 + branch_w + 1 + cw + 2 + arrow_w + 2
    lines.append(" " + st.c(st.tr("col_cloud").ljust(head_pad - 1), "bold") + st.c(st.tr("col_computer"), "bold"))
    for name, pairs in groups.items():
        label = _remote_label(name, report, st)
        lines.append(" " + st.c(shorten(label, st.width - 2, s["ell"]), "bold"))
        if not pairs:
            lines.append("  " + s["last"] + " " + st.c(st.tr("no_jobs_for_remote"), "dim"))
            continue
        for idx, p in enumerate(pairs):
            branch = s["last"] if idx == len(pairs) - 1 else s["tee"]
            cloud = shorten(p.remote_path or "/", cw, s["ell"]).ljust(cw)
            arrow = s.get(p.direction, s["both"]).center(arrow_w)
            local = shorten(local_text(p), lw, s["ell"]).ljust(lw)
            mark, color = pair_mark(p, st)
            row = f"  {branch} {cloud}  {st.c(arrow, 'blue')}  {local}  {st.c(mark, color)}"
            lines.append(row.rstrip())
    lines.append("")
    return lines


def _timer_value(j: Job, st: Style) -> str:
    tm = j.timer
    if j.method == "mount":
        if any(p.mounted_now for p in j.pairs):
            return st.tr("mount_running")
        return st.tr("mount_not_running")
    if tm is None:
        return st.tr("timer_none")
    every = fmt_interval(tm.interval_seconds, st)
    parts: List[str] = []
    if j.source == "cron":
        parts.append(st.tr("cron_schedule", schedule=j.schedule))
    elif tm.enabled is False:
        parts.append(st.tr("timer_disabled"))
    elif tm.enabled is None:
        parts.append(st.tr("unknown"))
    elif tm.next_run:
        parts.append(st.tr("timer_enabled_next", time=fmt_when(tm.next_run, st)))
    else:
        parts.append(st.tr("timer_enabled"))
    if every:
        parts.append(st.tr("timer_every", interval=every))
    elif tm.schedule and j.source != "cron":
        parts.append(tm.schedule)
    return ", ".join(parts)


def _last_run_value(j: Job, st: Style) -> Tuple[str, Optional[str]]:
    o = j.service.last_outcome
    if o == "success":
        return st.tr("last_run_success"), "green"
    if o == "failed":
        return st.tr("last_run_failed"), "red"
    if o == "never":
        return st.tr("last_run_never"), "amber"
    return st.tr("unknown"), "grey"


def _client_id_value(j: Job, report: Report, st: Style) -> Optional[str]:
    names = {p.remote for p in j.pairs}
    vals = [r.own_client_id for r in report.remotes if r.name in names and r.type == "drive"]
    if not vals:
        return None
    if any(v is False for v in vals):
        return st.tr("no")
    return st.tr("yes") if all(vals) else st.tr("unknown")


def _kv_grid(items: Sequence[Tuple[str, str, Optional[str]]], st: Style) -> List[str]:
    """Lay out (label, value, color) items in two columns when they fit."""
    if not items:
        return []
    lab_w = max(len(lbl) for lbl, _, _ in items)
    cells = [(f"{lbl.ljust(lab_w)} : {val}", f"{lbl.ljust(lab_w)} : " + (st.c(val, col) if col else val))
             for lbl, val, col in items]
    col_w = max(len(plain) for plain, _ in cells) + 3
    out: List[str] = []
    if 1 + col_w * 2 <= st.width:
        for i in range(0, len(cells), 2):
            left_plain, left = cells[i]
            row = " " + left
            if i + 1 < len(cells):
                row += " " * (col_w - len(left_plain)) + cells[i + 1][1]
            out.append(row)
    else:
        out = [" " + colored for _, colored in cells]
    return out


def _jobs_section(report: Report, st: Style) -> List[str]:
    lines: List[str] = []
    for j in report.jobs:
        if len(report.jobs) > 1:
            src = st.tr(f"src_{j.source}")
            lines.append(" " + st.c(f"{st.sym['bullet']} {j.name}", "bold") + f"  ({src})")
        method = st.tr(f"method_{j.method}") if j.method in (
            "bisync", "sync", "copy", "move", "mount") else j.method
        items: List[Tuple[str, str, Optional[str]]] = [
            (st.tr("method"), method, None),
            (st.tr("timer"), _timer_value(j, st), None),
        ]
        if j.method != "mount":
            val, col = _last_run_value(j, st)
            items.append((st.tr("last_run"), val, col))
        cid = _client_id_value(j, report, st)
        if cid is not None:
            items.append((st.tr("own_client_id"), cid, None))
        lines.extend(_kv_grid(items, st))
        lines.append("")
    return lines


def _wrap(text: str, width: int, indent: str) -> List[str]:
    """Word-wrap; long tokens (paths, URLs, commands) are never split."""
    words = text.split(" ")
    out: List[str] = []
    cur = ""
    for w in words:
        if cur and len(indent) + len(cur) + 1 + len(w) > width:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}" if cur else w
    if cur:
        out.append(cur)
    return out


def _issue_lines(issues: Sequence[Issue], report: Report, st: Style) -> List[str]:
    s = st.sym
    shown = [i for i in issues if i.level in ("warn", "problem")]
    if shown:
        shown += [i for i in issues if i.level == "info"]
    if not shown:
        return []
    lines = [" " + st.c(st.tr("notes_title"), "bold")]
    seen = set()
    order = {"problem": 0, "warn": 1, "info": 2}
    for i in sorted(shown, key=lambda x: order[x.level]):
        params = {k: tilde(v, st.home) for k, v in i.params.items()}
        msg = st.tr(i.code, **params)
        fix = st.tr(i.fix, **i.fix_params) if i.fix else ""
        key = (msg, fix)
        if key in seen:
            continue
        seen.add(key)
        sym, color = {"problem": (s["bad"], "red"), "warn": (s["warn"], "amber"),
                      "info": (s["info"], "blue")}[i.level]
        body = _wrap(msg, st.width, "   ")
        lines.append(" " + st.c(sym, color) + " " + body[0])
        lines.extend("   " + b for b in body[1:])
        for d in i.details:
            limit = st.width - 6
            d = d if len(d) <= limit else d[: limit - len(s["ell"])] + s["ell"]
            lines.append("     " + st.c(d, "dim"))
        if fix:
            fl = _wrap(f"{s['fix']} {st.tr('what_to_do')}: {fix}", st.width, "   ")
            lines.extend("   " + x for x in fl)
    lines.append("")
    return lines


def _next_steps(st: Style) -> List[str]:
    return [
        " " + st.c(st.tr("next_steps"), "bold"),
        "  1. " + st.tr("step_install"),
        "  2. " + st.tr("step_client_id", url=RCLONE_DRIVE_DOCS),
        "  3. " + st.tr("step_config"),
        "",
    ]


# ---------------------------------------------------------------- entry point

def render(report: Report, style: Style) -> str:
    st = style
    st.width = max(MIN_WIDTH, min(MAX_WIDTH, st.width))
    lines = _header(report, st)

    if not report.rclone_installed:
        lines.append(" " + st.c(st.sym["bad"], "red") + " " + st.tr("rclone_missing"))
        if report.rclone_kind in ("snap", "flatpak"):
            lines.append("   " + st.tr("rclone_from", kind=report.rclone_kind))
        lines.append("   " + st.sym["fix"] + " " + st.tr("rclone_install_hint", url=RCLONE_INSTALL_URL))
        lines.append("")
        lines.extend(_next_steps(st))
        return "\n".join(lines).rstrip() + "\n"

    if report.status == STATUS_NOT_CONNECTED:
        key = {"missing": "config_missing", "empty": "config_empty"}.get(report.config_state)
        lines.append(" " + st.c(st.tr("not_connected_title"), "bold"))
        if key:
            lines.append("   " + st.c(st.tr(key), "dim"))
        lines.append("")
        lines.extend(_next_steps(st))
        return "\n".join(lines).rstrip() + "\n"

    lines.extend(_pairs_table(report, st))
    lines.extend(_jobs_section(report, st))
    lines.extend(_issue_lines(report.issues, report, st))
    lines.append(" " + st.c(st.tr("read_only_note"), "dim"))
    return "\n".join(lines).rstrip() + "\n"
