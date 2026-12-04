"""Detectors: gather everything into one Report. Read-only, no secrets.

Every detector is wrapped so that one failure never crashes the report;
anything we could not find out stays None ("unknown"), never "OK".
"""

from __future__ import annotations

import datetime as _dt
import getpass
import os
import re
import shutil
import socket
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Sequence

from . import __version__
from .confparse import ConfigInfo, RemoteConf, read_config
from .runner import ONLINE_TIMEOUT, CommandNotAllowed, Runner
from .units import (
    CronLine,
    Pair,
    RcloneCommand,
    ScriptRef,
    TimerFile,
    bisync_listings_present,
    classify_journal,
    command_to_pairs,
    find_commands,
    parse_crontab,
    parse_rclone_args,
    parse_exec_line,
    parse_script,
    parse_timer,
    parse_unit_text,
    _split,
)

MAX_UNIT_BYTES = 256 * 1024
MAX_SCRIPT_BYTES = 64 * 1024

STATUS_OK = "OK"
STATUS_WARN = "WARN"
STATUS_PROBLEM = "PROBLEM"
STATUS_NOT_CONNECTED = "NOT CONNECTED"


# ---------------------------------------------------------------- data model

@dataclass
class Issue:
    level: str                 # info | warn | problem
    code: str                  # i18n key of the message
    params: Dict[str, str] = field(default_factory=dict)
    fix: Optional[str] = None  # i18n key of the "what to do" line
    fix_params: Dict[str, str] = field(default_factory=dict)
    details: List[str] = field(default_factory=list)  # e.g. journal lines


@dataclass
class RemoteInfo:
    name: str
    type: str
    type_name: str
    own_client_id: Optional[bool]   # None = not applicable / unknown
    authorised: Optional[bool]      # None = not an OAuth remote
    wraps: List[str] = field(default_factory=list)


@dataclass
class PairInfo:
    method: str
    direction: str
    remote: str
    remote_path: str
    local_path: str
    local_is_remote: bool = False
    local_exists: Optional[bool] = None
    first_sync_done: Optional[bool] = None     # bisync only
    remote_exists: Optional[bool] = None       # only with --online
    mounted_now: Optional[bool] = None         # mount only

    @property
    def ok(self) -> Optional[bool]:
        checks = [self.local_exists, self.first_sync_done, self.remote_exists]
        if self.local_is_remote:
            checks[0] = True
        if self.method != "bisync":
            checks[1] = True
        if any(c is False for c in checks):
            return False
        if self.local_exists is None and not self.local_is_remote:
            return None
        return True


@dataclass
class TimerInfo:
    unit: str
    exists: bool = True
    enabled: Optional[bool] = None
    active: Optional[bool] = None
    next_run: Optional[str] = None     # "YYYY-MM-DD HH:MM"
    last_run: Optional[str] = None
    interval_seconds: Optional[int] = None
    schedule: str = ""


@dataclass
class ServiceState:
    result: Optional[str] = None        # systemd Result=
    exit_status: Optional[int] = None
    last_outcome: Optional[str] = None  # success | failed | never | None(unknown)
    error_kind: Optional[str] = None
    journal: List[str] = field(default_factory=list)


@dataclass
class Job:
    source: str                 # systemd-user | systemd-system | cron | process
    name: str                   # unit name, "crontab" or "pid N"
    method: str
    pairs: List[PairInfo] = field(default_factory=list)
    timer: Optional[TimerInfo] = None
    service: ServiceState = field(default_factory=ServiceState)
    schedule: str = ""          # cron schedule


@dataclass
class Report:
    tool_version: str = __version__
    user: str = ""
    host: str = ""
    rclone_installed: bool = False
    rclone_version: Optional[str] = None
    rclone_kind: Optional[str] = None   # native | snap | flatpak
    config_path: str = ""
    config_state: str = "missing"       # ok | missing | empty | encrypted | unreadable
    remotes: List[RemoteInfo] = field(default_factory=list)
    jobs: List[Job] = field(default_factory=list)
    issues: List[Issue] = field(default_factory=list)
    online_checked: bool = False
    status: str = STATUS_NOT_CONNECTED

    @property
    def exit_code(self) -> int:
        if not self.rclone_installed or self.status == STATUS_NOT_CONNECTED:
            return 2
        return 1 if self.status == STATUS_PROBLEM else 0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["exit_code"] = self.exit_code
        return d


# ---------------------------------------------------------------- host access

@dataclass
class Host:
    """Everything the collector may look at. Tests build a fake one."""
    home: Path
    environ: Mapping[str, str]
    runner: Runner
    user: str = ""
    hostname: str = ""
    proc_root: Path = Path("/proc")
    system_unit_dirs: Sequence[Path] = (Path("/etc/systemd/system"),)
    system_dirs_root: Path = Path("/")   # for snap/flatpak detection
    check_system_units: bool = True
    # Privacy limits (used e.g. for a first run on a real machine):
    # only_units = read ONLY these unit files from ~/.config/systemd/user
    # (no directory listing, no drop-ins, no template instances).
    only_units: Optional[Sequence[str]] = None
    check_cron: bool = True
    check_processes: bool = True
    check_journal: bool = True
    read_scripts: bool = True

    @classmethod
    def real(cls, allow_network: bool = False) -> "Host":
        try:
            user = getpass.getuser()
        except Exception:
            user = os.environ.get("USER", "")
        return cls(
            home=Path.home(),
            environ=os.environ,
            runner=Runner(allow_network=allow_network),
            user=user,
            hostname=socket.gethostname(),
        )

    def user_unit_dirs(self) -> List[Path]:
        cfg = Path(self.environ.get("XDG_CONFIG_HOME") or self.home / ".config")
        data = Path(self.environ.get("XDG_DATA_HOME") or self.home / ".local/share")
        if self.only_units is not None:
            return [cfg / "systemd/user"]
        return [cfg / "systemd/user", data / "systemd/user"]

    def cache_dir(self) -> Path:
        return Path(self.environ.get("XDG_CACHE_HOME") or self.home / ".cache") / "rclone"


def _read_text(path: Path, limit: int) -> Optional[str]:
    try:
        if not path.is_file():
            return None
        with path.open("rb") as fh:
            return fh.read(limit).decode("utf-8", errors="replace")
    except OSError:
        return None


def _guard(report: Report, fn: Callable[[], None]) -> None:
    """Run one detector; a crash in it must not crash the report."""
    try:
        fn()
    except CommandNotAllowed:
        raise  # programming error: must surface in tests
    except Exception:  # noqa: BLE001 - deliberate: degrade to "unknown"
        pass


# ---------------------------------------------------------------- detectors

def detect_rclone(host: Host, report: Report) -> None:
    res = host.runner.run(["rclone", "version"])
    report.rclone_installed = res.error != "not_found"
    if report.rclone_installed:
        m = re.search(r"rclone v?(\d+\.\d+(?:\.\d+)?)", res.stdout)
        report.rclone_version = m.group(1) if m else None
    path_env = host.environ.get("PATH", "")
    found = shutil.which("rclone", path=path_env) or ""
    if "/snap/" in found:
        report.rclone_kind = "snap"
    elif "flatpak" in found:
        report.rclone_kind = "flatpak"
    elif found:
        report.rclone_kind = "native"
    if not report.rclone_installed:
        root = host.system_dirs_root
        if (root / "snap/bin/rclone").exists():
            report.rclone_kind = "snap"
        for d in (root / "var/lib/flatpak/exports/bin", host.home / ".local/share/flatpak/exports/bin"):
            try:
                if d.is_dir() and any("rclone" in p.name.lower() for p in d.iterdir()):
                    report.rclone_kind = "flatpak"
            except OSError:
                pass


def find_config_path(host: Host, report: Report) -> Optional[Path]:
    env_path = host.environ.get("RCLONE_CONFIG")
    if env_path:
        return Path(env_path)
    if report.rclone_installed:
        res = host.runner.run(["rclone", "config", "file"])
        if res.ok:
            lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
            if lines and lines[-1].startswith("/"):
                return Path(lines[-1])
    cfg = Path(host.environ.get("XDG_CONFIG_HOME") or host.home / ".config")
    return cfg / "rclone/rclone.conf"


def _remote_info(r: RemoteConf) -> RemoteInfo:
    return RemoteInfo(
        name=r.name,
        type=r.type,
        type_name=r.type_name,
        own_client_id=r.has_client_id if r.uses_oauth else None,
        authorised=r.authorised,
        wraps=list(r.wraps),
    )


def _systemctl_show(host: Host, scope_user: bool, unit: str, props: Sequence[str]) -> Optional[Dict[str, str]]:
    argv = ["systemctl"] + (["--user"] if scope_user else []) + [
        "show", unit, "--property=" + ",".join(props)]
    res = host.runner.run(argv)
    if not res.ok:
        return None
    out: Dict[str, str] = {}
    for line in res.stdout.splitlines():
        k, sep, v = line.partition("=")
        if sep:
            out[k.strip()] = v.strip()
    return out


_TS_RE = re.compile(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})")


def _timestamp(value: Optional[str]) -> Optional[str]:
    if not value or value in ("n/a", "0"):
        return None
    m = _TS_RE.search(value)
    return f"{m.group(1)} {m.group(2)}" if m else None


@dataclass
class _UnitFile:
    name: str
    scope_user: bool
    sections: Dict[str, Dict[str, List[str]]]
    instance: Optional[str] = None


def _load_units(dirs: Sequence[Path], scope_user: bool, suffix: str,
                must_contain: Optional[str],
                only: Optional[Sequence[str]] = None) -> List[_UnitFile]:
    found: Dict[str, _UnitFile] = {}
    if only is not None:
        # Read exactly the named files; never list the folder or read others.
        for d in dirs:
            for name in only:
                p = d / name
                if not name.endswith(suffix) or name in found or "/" in name:
                    continue
                text = _read_text(p, MAX_UNIT_BYTES)
                if text is not None and (not must_contain or must_contain in text):
                    found[name] = _UnitFile(name, scope_user, parse_unit_text(text))
        return list(found.values())
    for d in dirs:
        try:
            if not d.is_dir():
                continue
            entries = sorted(d.iterdir())
        except OSError:
            continue
        for p in entries:
            if not p.name.endswith(suffix) or p.name in found:
                continue
            try:
                if p.is_symlink() and os.readlink(p) == "/dev/null":
                    continue  # masked
            except OSError:
                continue
            text = _read_text(p, MAX_UNIT_BYTES)
            if text is None:
                continue
            dropin = d / (p.name + ".d")
            try:
                if dropin.is_dir():
                    for conf in sorted(dropin.glob("*.conf")):
                        text += "\n" + (_read_text(conf, MAX_UNIT_BYTES) or "")
            except OSError:
                pass
            if must_contain and must_contain not in text:
                continue
            found[p.name] = _UnitFile(p.name, scope_user, parse_unit_text(text))
    return list(found.values())


def _template_instances(dirs: Sequence[Path], template: str) -> List[str]:
    """Enabled instances of a template unit (foo@.service -> foo@bar.service)."""
    prefix = template.split("@", 1)[0] + "@"
    suffix = template.rsplit(".", 1)[-1]
    out: List[str] = []
    for d in dirs:
        try:
            for wants in d.glob("*.wants"):
                for p in wants.iterdir():
                    if p.name.startswith(prefix) and p.name.endswith("." + suffix):
                        inst = p.name[len(prefix):-(len(suffix) + 1)]
                        if inst and inst not in out:
                            out.append(inst)
        except OSError:
            continue
    return out


def _script_commands(host: Host, ref: ScriptRef) -> List[RcloneCommand]:
    if not host.read_scripts:
        return []
    raw = ref.path
    path = Path(str(host.home) + raw[1:]) if raw.startswith("~") else Path(raw)
    text = _read_text(path, MAX_SCRIPT_BYTES)
    if text is None or "\x00" in text:
        return []
    return parse_script(text, str(host.home), host.user)


def _commands_from_exec(host: Host, lines: Sequence[str], instance: Optional[str],
                        shell: bool = False) -> List[RcloneCommand]:
    cmds: List[RcloneCommand] = []
    for line in lines:
        if shell:
            items = find_commands(_shell_tokens(line, str(host.home)))
        else:
            items = parse_exec_line(line, str(host.home), host.user, instance)
        for item in items:
            if isinstance(item, RcloneCommand):
                cmds.append(item)
            elif isinstance(item, ScriptRef):
                cmds.extend(_script_commands(host, item))
    return cmds


def _shell_tokens(line: str, home: str) -> List[str]:
    line = line.replace("$HOME", home).replace("${HOME}", home)
    return [home + t[1:] if t == "~" or t.startswith("~/") else t
            for t in _split(line, shell=True)]


def _pair_infos(host: Host, cmds: Sequence[RcloneCommand]) -> List[PairInfo]:
    infos: List[PairInfo] = []
    for cmd in cmds:
        for p in command_to_pairs(cmd, str(host.home)):
            infos.append(_check_pair(host, p))
    return infos


def _bisync_names(host: Host, workdir: Optional[str]) -> Optional[List[str]]:
    d = Path(workdir) if workdir else host.cache_dir() / "bisync"
    try:
        if not d.exists():
            return []
        return [p.name for p in d.iterdir()]   # names only, never contents
    except OSError:
        return None


def _check_pair(host: Host, p: Pair) -> PairInfo:
    info = PairInfo(
        method=p.method, direction=p.direction, remote=p.remote,
        remote_path=p.remote_path, local_path=p.local_path,
        local_is_remote=p.local_is_remote,
    )
    if not p.local_is_remote and p.local_path.startswith("/"):
        try:
            info.local_exists = Path(p.local_path).is_dir()
        except OSError:
            info.local_exists = None
    if p.method == "bisync":
        names = _bisync_names(host, p.workdir)
        if names is not None:
            remote_spec = f"{p.remote}:{p.remote_path}"
            info.first_sync_done = (
                bisync_listings_present(names, remote_spec, p.local_path)
                or p.resync_in_command
            )
    return info


def _job_method(pairs: Sequence[PairInfo], cmds: Sequence[RcloneCommand]) -> str:
    methods = [p.method for p in pairs] or [c.subcommand for c in cmds]
    return methods[0] if methods else "unknown"


def detect_systemd(host: Host, report: Report) -> None:
    scopes = [(True, host.user_unit_dirs())]
    if host.check_system_units:
        scopes.append((False, list(host.system_unit_dirs)))
    for scope_user, dirs in scopes:
        only = host.only_units if scope_user else None
        services = _load_units(dirs, scope_user, ".service",
                               "rclone" if not scope_user else None, only)
        timers = {t.name: t for t in _load_units(dirs, scope_user, ".timer", None, only)}
        timer_files: Dict[str, TimerFile] = {}
        for name, tu in timers.items():
            tf = parse_timer(name, tu.sections)
            timer_files[tf.unit] = tf
        for svc in services:
            exec_lines = svc.sections.get("Service", {}).get("ExecStart", [])
            instances: List[Optional[str]] = [None]
            if svc.name.endswith("@.service") and host.only_units is None:
                instances = list(_template_instances(dirs, svc.name)) or [None]
            for inst in instances:
                cmds = _commands_from_exec(host, exec_lines, inst)
                if not cmds:
                    continue
                unit = svc.name.replace("@.", f"@{inst}.") if inst else svc.name
                pairs = _pair_infos(host, cmds)
                job = Job(
                    source="systemd-user" if scope_user else "systemd-system",
                    name=unit,
                    method=_job_method(pairs, cmds),
                    pairs=pairs,
                )
                tf = timer_files.get(unit) or timer_files.get(svc.name)
                if tf is not None:
                    job.timer = _timer_state(host, scope_user, tf)
                job.service = _service_state(host, scope_user, unit, job.timer)
                report.jobs.append(job)


def _timer_state(host: Host, scope_user: bool, tf: TimerFile) -> TimerInfo:
    ti = TimerInfo(unit=tf.name, interval_seconds=tf.interval_seconds, schedule=tf.schedule)
    props = _systemctl_show(host, scope_user, tf.name, [
        "UnitFileState", "ActiveState", "NextElapseUSecRealtime", "LastTriggerUSec"])
    if props is not None:
        ufs = props.get("UnitFileState", "")
        if ufs:
            ti.enabled = ufs in ("enabled", "enabled-runtime", "static", "alias", "linked")
        act = props.get("ActiveState", "")
        if act:
            ti.active = act == "active"
        ti.next_run = _timestamp(props.get("NextElapseUSecRealtime"))
        ti.last_run = _timestamp(props.get("LastTriggerUSec"))
        if ti.next_run is None and ti.last_run and tf.interval_seconds and ti.active:
            # Monotonic timers (OnUnitActiveSec=...) have no realtime "next";
            # estimate it as last trigger + interval.
            try:
                last = _dt.datetime.strptime(ti.last_run, "%Y-%m-%d %H:%M")
                nxt = last + _dt.timedelta(seconds=tf.interval_seconds)
                ti.next_run = nxt.strftime("%Y-%m-%d %H:%M")
            except ValueError:
                pass
    return ti


def _service_state(host: Host, scope_user: bool, unit: str, timer: Optional[TimerInfo]) -> ServiceState:
    st = ServiceState()
    props = _systemctl_show(host, scope_user, unit, [
        "Result", "ExecMainStatus", "ActiveState", "ExecMainExitTimestamp", "ExecMainStartTimestamp"])
    if props is None:
        return st
    st.result = props.get("Result") or None
    status = props.get("ExecMainStatus", "")
    st.exit_status = int(status) if status.lstrip("-").isdigit() else None
    ran = bool(_timestamp(props.get("ExecMainStartTimestamp")) or _timestamp(
        props.get("ExecMainExitTimestamp")) or (timer and timer.last_run))
    failed = props.get("ActiveState") == "failed" or (
        st.result not in (None, "success") or (st.exit_status not in (None, 0)))
    if failed:
        st.last_outcome = "failed"
    elif st.result == "success" and ran:
        st.last_outcome = "success"
    elif st.result == "success":
        st.last_outcome = "never"
    if failed and scope_user and host.check_journal:
        res = host.runner.run(["journalctl", "--user", "-u", unit, "-n", "20", "--no-pager"])
        if res.ok:
            st.error_kind, st.journal = classify_journal(res.stdout.splitlines())
    return st


def detect_cron(host: Host, report: Report) -> None:
    res = host.runner.run(["crontab", "-l"])
    if not res.ok:
        return
    for cl in parse_crontab(res.stdout):
        cmds = _commands_from_exec(host, [cl.command], None, shell=True)
        if not cmds:
            continue
        pairs = _pair_infos(host, cmds)
        job = Job(source="cron", name="crontab", method=_job_method(pairs, cmds),
                  pairs=pairs, schedule=cl.schedule)
        job.timer = TimerInfo(unit="cron", exists=True, enabled=True, active=True,
                              interval_seconds=cl.interval_seconds, schedule=cl.schedule)
        report.jobs.append(job)


def detect_mount_processes(host: Host, report: Report) -> List[RcloneCommand]:
    mounts: List[RcloneCommand] = []
    try:
        entries = [p for p in host.proc_root.iterdir() if p.name.isdigit()]
    except OSError:
        return mounts
    for p in entries:
        try:
            raw = (p / "cmdline").read_bytes()[:8192]
        except OSError:
            continue
        argv = [a.decode("utf-8", "replace") for a in raw.split(b"\0") if a]
        if not argv or os.path.basename(argv[0]) != "rclone":
            continue
        cmd = parse_rclone_args(argv[1:])
        if cmd and cmd.subcommand in ("mount", "nfsmount"):
            mounts.append(cmd)
    # mark known mount jobs as running, add unknown ones as process jobs
    known = {(pi.remote, pi.remote_path, pi.local_path)
             for j in report.jobs for pi in j.pairs if pi.method == "mount"}
    for cmd in mounts:
        for p in command_to_pairs(cmd, str(host.home)):
            key = (p.remote, p.remote_path, p.local_path)
            if key in known:
                for j in report.jobs:
                    for pi in j.pairs:
                        if (pi.remote, pi.remote_path, pi.local_path) == key:
                            pi.mounted_now = True
                continue
            info = _check_pair(host, p)
            info.mounted_now = True
            report.jobs.append(Job(source="process", name="rclone mount", method="mount", pairs=[info]))
            known.add(key)
    for j in report.jobs:
        for pi in j.pairs:
            if pi.method == "mount" and pi.mounted_now is None:
                pi.mounted_now = False
    return mounts


def online_commands(report: Report) -> List[List[str]]:
    seen: List[List[str]] = []
    for j in report.jobs:
        for p in j.pairs:
            argv = ["rclone", "lsd", f"{p.remote}:{p.remote_path}", "--max-depth", "0"]
            if p.remote and argv not in seen:
                seen.append(argv)
    return seen


def detect_online(host: Host, report: Report) -> None:
    report.online_checked = True
    for argv in online_commands(report):
        res = host.runner.run(argv, timeout=ONLINE_TIMEOUT)
        if res.ok:
            exists: Optional[bool] = True
        elif res.returncode is not None and re.search(
                r"directory not found|not found|doesn't exist", res.stderr, re.I):
            exists = False
        else:
            exists = None
        for j in report.jobs:
            for p in j.pairs:
                if f"{p.remote}:{p.remote_path}" == argv[2]:
                    p.remote_exists = exists


# ---------------------------------------------------------------- issues

def _fmt_pair(p: PairInfo) -> str:
    return f"{p.remote}:{p.remote_path}"


def build_issues(report: Report) -> None:
    add = report.issues.append
    if not report.rclone_installed:
        add(Issue("problem", "rclone_missing", fix="rclone_install_hint",
                  fix_params={"url": "https://rclone.org/install/"}))
    if report.config_state == "encrypted":
        add(Issue("warn", "config_encrypted"))
    names = {r.name for r in report.remotes}
    for r in report.remotes:
        if r.type == "drive" and r.own_client_id is False:
            add(Issue("warn", "no_client_id", {"remote": r.name}, fix="fix_client_id",
                      fix_params={"url": "https://rclone.org/drive/#making-your-own-client-id"}))
        elif r.type == "drive" and r.own_client_id:
            add(Issue("info", "consent_hint", {"remote": r.name}))
        if r.authorised is False:
            add(Issue("problem", "token_missing", {"remote": r.name}, fix="fix_reconnect",
                      fix_params={"remote": r.name}))
    for j in report.jobs:
        if j.source.startswith("systemd") and j.method != "mount":
            if j.timer is None:
                add(Issue("warn", "no_timer_warn", {"unit": j.name}, fix="fix_no_timer"))
            elif j.timer.enabled is False:
                add(Issue("warn", "timer_disabled_warn", {"unit": j.timer.unit},
                          fix="fix_timer_disabled", fix_params={"unit": j.timer.unit}))
        if j.service.last_outcome == "failed":
            kind = j.service.error_kind
            msg, fix, fp = {
                "safety_abort": ("err_safety_abort", "fix_safety_abort", {}),
                "invalid_grant": ("err_invalid_grant", "fix_reconnect",
                                  {"remote": j.pairs[0].remote if j.pairs else "REMOTE"}),
                "needs_resync": ("first_sync_missing", "fix_first_sync", {}),
                "dns": ("err_dns", "fix_dns", {}),
            }.get(kind or "", ("err_generic", "fix_generic", {"unit": j.name}))
            add(Issue("problem", "service_failed", {"unit": j.name}, details=list(j.service.journal)))
            add(Issue("problem", msg, {"unit": j.name}, fix=fix, fix_params=fp))
            if kind == "invalid_grant":
                add(Issue("info", "consent_hint"))
        for p in j.pairs:
            if report.config_state == "ok" and p.remote and p.remote not in names:
                add(Issue("problem", "remote_unknown", {"remote": p.remote}, fix="fix_remote_unknown"))
            if p.local_exists is False:
                add(Issue("problem", "local_missing", {"path": p.local_path}, fix="fix_local_missing"))
            if p.method == "bisync" and p.first_sync_done is False:
                add(Issue("warn", "first_sync_missing", {"pair": _fmt_pair(p)}, fix="fix_first_sync"))
            if p.remote_exists is False:
                add(Issue("problem", "remote_path_missing", {"path": _fmt_pair(p)}))
    # de-duplicate (same code + params)
    seen = set()
    unique: List[Issue] = []
    for i in report.issues:
        key = (i.level, i.code, tuple(sorted(i.params.items())))
        if key not in seen:
            seen.add(key)
            unique.append(i)
    report.issues = unique


def compute_status(report: Report) -> str:
    if not report.rclone_installed:
        return STATUS_PROBLEM
    levels = {i.level for i in report.issues}
    if "problem" in levels:
        return STATUS_PROBLEM
    if not report.remotes and not report.jobs:
        return STATUS_NOT_CONNECTED
    if "warn" in levels:
        return STATUS_WARN
    return STATUS_OK


# ---------------------------------------------------------------- entry point

def collect(host: Host, online: bool = False,
            on_online: Optional[Callable[[List[List[str]]], None]] = None) -> Report:
    """Build the report. With online=True, `on_online` is told the exact
    read-only network commands before any of them runs."""
    report = Report(user=host.user, host=host.hostname)
    _guard(report, lambda: detect_rclone(host, report))

    config: List[ConfigInfo] = []

    def do_config() -> None:
        path = find_config_path(host, report)
        info = read_config(path)
        config.append(info)
        report.config_path = info.path
        report.config_state = info.state
        report.remotes = [_remote_info(r) for r in info.remotes]

    _guard(report, do_config)
    _guard(report, lambda: detect_systemd(host, report))
    if host.check_cron:
        _guard(report, lambda: detect_cron(host, report))
    if host.check_processes:
        _guard(report, lambda: detect_mount_processes(host, report))
    if online and report.rclone_installed:
        if on_online is not None:
            on_online(online_commands(report))
        _guard(report, lambda: detect_online(host, report))
    _guard(report, lambda: build_issues(report))
    report.status = compute_status(report)
    return report
