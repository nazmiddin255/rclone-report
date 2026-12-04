"""Pure-Python view model for the window (no GTK import here).

The window shows exactly the same Report as the terminal; this module only
turns it into plain strings so it can be tested without a display.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple

from .collect import STATUS_NOT_CONNECTED, STATUS_OK, STATUS_PROBLEM, STATUS_WARN, Report
from .i18n import RCLONE_DRIVE_DOCS, RCLONE_INSTALL_URL, t
from .render_terminal import (
    UNICODE,
    Style,
    _client_id_value,
    _last_run_value,
    _timer_value,
    pair_mark,
    shorten,
    tilde,
)

STATE_BY_STATUS = {
    STATUS_OK: "ok", STATUS_WARN: "warn", STATUS_PROBLEM: "problem",
    STATUS_NOT_CONNECTED: "grey",
}
PILL_KEY = {
    STATUS_OK: "status_ok", STATUS_WARN: "status_warn", STATUS_PROBLEM: "status_problem",
    STATUS_NOT_CONNECTED: "status_not_connected",
}
COLOR_TO_STATE = {"green": "ok", "amber": "warn", "red": "problem", "grey": "grey", None: "plain"}


@dataclass
class Row:
    cloud: str
    arrow: str
    local: str
    mark: str
    state: str          # ok | warn | problem | grey


@dataclass
class Banner:
    state: str          # warn | problem | info
    text: str
    fix: str = ""
    details: List[str] = field(default_factory=list)


@dataclass
class GuiModel:
    lang: str
    window_title: str
    title: str
    state: str                       # ok | warn | problem | grey
    pill: str
    cloud_name: str = ""
    cloud_type: str = ""
    arrow_label: str = ""
    two_way: bool = True
    computer_label: str = ""
    rows: List[Row] = field(default_factory=list)
    timer_title: str = ""
    timer_value: str = ""
    last_title: str = ""
    last_value: str = ""
    last_state: str = "plain"
    banners: List[Banner] = field(default_factory=list)
    steps_title: str = ""
    steps: List[str] = field(default_factory=list)
    hint: str = ""
    command: str = "rclone-report"
    copy_label: str = ""
    copied_label: str = ""
    close_label: str = ""
    read_only_note: str = ""
    labels: Tuple[str, str] = ("", "")   # column titles: cloud, computer

    def all_text(self) -> str:
        """Every visible string, for tests (e.g. the secret test)."""
        parts = [self.window_title, self.title, self.pill, self.cloud_name, self.cloud_type,
                 self.arrow_label, self.computer_label, self.timer_title, self.timer_value,
                 self.last_title, self.last_value, self.steps_title, self.hint, self.command,
                 self.copy_label, self.copied_label, self.close_label, self.read_only_note,
                 *self.labels, *self.steps]
        for r in self.rows:
            parts += [r.cloud, r.arrow, r.local, r.mark]
        for b in self.banners:
            parts += [b.text, b.fix, *b.details]
        return "\n".join(parts)


def build_model(report: Report, lang: str, home: str = "") -> GuiModel:
    st = Style(lang=lang, color=False, ascii=False, width=100, home=home)
    tr = st.tr
    m = GuiModel(
        lang=lang,
        window_title="Rclone report",
        title=f"{t('title', 'uz')} / {t('title', 'en')}" if lang == "uz" else t("title", "en"),
        state=STATE_BY_STATUS[report.status],
        pill=tr(PILL_KEY[report.status]),
        hint=tr("hint_terminal"),
        copy_label=tr("copy"),
        copied_label=tr("copied"),
        close_label=tr("close"),
        read_only_note=tr("read_only_note"),
        labels=(tr("cloud"), tr("computer")),
    )
    user_host = f"{report.user}@{report.host}" if report.user else report.host
    m.computer_label = user_host or tr("computer")

    connected = report.rclone_installed and report.status != STATUS_NOT_CONNECTED
    if not connected:
        m.steps_title = tr("not_connected_title") if report.rclone_installed else tr("rclone_missing")
        m.steps = [tr("step_install"), tr("step_client_id", url=RCLONE_DRIVE_DOCS), tr("step_config")]
        if not report.rclone_installed:
            m.banners.append(Banner("problem", tr("rclone_missing"),
                                    tr("rclone_install_hint", url=RCLONE_INSTALL_URL)))
        return m

    # Diagram: the first cloud used by a job (or the first configured one).
    names = [p.remote for j in report.jobs for p in j.pairs] + [r.name for r in report.remotes]
    if names:
        m.cloud_name = names[0]
        r = next((x for x in report.remotes if x.name == names[0]), None)
        m.cloud_type = r.type_name if r else tr("unknown")
    directions = {p.direction for j in report.jobs for p in j.pairs}
    m.two_way = not directions or "both" in directions
    m.arrow_label = tr("arrow_two_way") if m.two_way else tr("arrow_one_way")

    single_remote = len({p.remote for j in report.jobs for p in j.pairs}) == 1
    for j in report.jobs:
        for p in j.pairs:
            mark, color = pair_mark(p, st)
            local = p.local_path if p.local_is_remote else tilde(p.local_path, home)
            # One cloud: its name is in the diagram, so show just the folder.
            cloud = (p.remote_path or "/") if single_remote else f"{p.remote}:{p.remote_path}"
            m.rows.append(Row(shorten(cloud, 36, "…"), UNICODE.get(p.direction, "⇄"),
                              shorten(local, 32, "…"), mark, COLOR_TO_STATE.get(color, "plain")))

    m.timer_title = tr("timer")
    m.last_title = tr("last_run")
    sync_jobs = [j for j in report.jobs if j.method != "mount"] or report.jobs
    if sync_jobs:
        j = sync_jobs[0]
        m.timer_value = _timer_value(j, st)
        val, color = _last_run_value(j, st)
        m.last_value = val
        m.last_state = COLOR_TO_STATE.get(color, "plain")
        cid = _client_id_value(j, report, st)
        if cid is not None:
            m.cloud_type += f" · {tr('own_client_id')}: {cid}"
    else:
        m.timer_value = tr("timer_none")
        m.last_value = tr("last_run_never")

    shown = [i for i in report.issues if i.level in ("warn", "problem")]
    if shown:
        shown += [i for i in report.issues if i.level == "info"]
    order = {"problem": 0, "warn": 1, "info": 2}
    seen = set()
    for i in sorted(shown, key=lambda x: order[x.level]):
        params = {k: tilde(v, home) for k, v in i.params.items()}
        text = tr(i.code, **params)
        fix = tr(i.fix, **i.fix_params) if i.fix else ""
        if (text, fix) in seen:
            continue
        seen.add((text, fix))
        m.banners.append(Banner(i.level, text, fix, list(i.details)))
    return m


def banner_prefix(state: str) -> str:
    return {"problem": UNICODE["bad"], "warn": UNICODE["warn"], "info": UNICODE["info"]}.get(state, "")
