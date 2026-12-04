"""Parse systemd unit files, cron lines and shell scripts for rclone commands.

Pure text parsing: nothing here reads files or runs commands. Only flag
NAMES are kept (values could be secrets such as --drive-client-secret);
values are kept only for a few path flags (--config, --workdir, --cache-dir).
"""

from __future__ import annotations

import os
import re
import shlex
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .confparse import sanitize_spec

SYNC_SUBCOMMANDS = {"bisync", "sync", "copy", "move", "copyto", "moveto", "mount", "nfsmount"}

# rclone flags that take a separate value ("--flag value").
VALUE_FLAGS = {
    "config", "log-file", "log-level", "log-format", "filter-from", "filters-file",
    "exclude-from", "include-from", "files-from", "files-from-raw", "exclude",
    "include", "filter", "exclude-if-present", "max-delete", "max-size", "min-size",
    "max-age", "min-age", "max-depth", "transfers", "checkers", "workdir",
    "backup-dir", "backup-dir1", "backup-dir2", "suffix", "compare",
    "conflict-resolve", "conflict-loser", "conflict-suffix", "max-lock",
    "check-filename", "check-sync", "retries", "retries-sleep",
    "low-level-retries", "bwlimit", "bwlimit-file", "cache-dir", "tpslimit",
    "tpslimit-burst", "timeout", "contimeout", "user-agent", "stats",
    "stats-log-level", "stats-unit", "vfs-cache-mode", "vfs-cache-max-size",
    "vfs-cache-max-age", "vfs-cache-poll-interval", "vfs-read-chunk-size",
    "vfs-read-chunk-size-limit", "vfs-write-back", "dir-cache-time",
    "attr-timeout", "poll-interval", "buffer-size", "uid", "gid", "umask",
    "dir-perms", "file-perms", "volname", "track-renames-strategy", "order-by",
    "max-transfer", "cutoff-mode", "password-command", "multi-thread-streams",
    "multi-thread-cutoff", "max-duration", "modify-window", "rc-addr",
    "drive-client-id", "drive-client-secret", "drive-token", "drive-root-folder-id",
    "drive-chunk-size", "drive-pacer-min-sleep", "drive-pacer-burst",
    "drive-impersonate", "drive-service-account-file", "drive-team-drive",
    "drive-shared-with-me", "fast-list-limit", "check-access-filename",
    "streaming-upload-cutoff", "user", "header", "bind", "ask-password",
}
KEEP_VALUE_FLAGS = {"config", "workdir", "cache-dir"}

SHELLS = {"sh", "bash", "dash", "zsh", "ksh"}
WRAPPER_PROGRAMS = {"env", "nice", "ionice", "nohup", "flock", "timeout", "chrt",
                    "systemd-inhibit", "caffeinate", "setsid", "stdbuf"}
SEPARATORS = {";", "&&", "||", "|", "&", "\n"}


@dataclass(frozen=True)
class RcloneCommand:
    subcommand: str
    positionals: Tuple[str, ...]
    flags: Tuple[str, ...] = ()            # flag names only, e.g. ("--resync",)
    options: Tuple[Tuple[str, str], ...] = ()  # only KEEP_VALUE_FLAGS values

    def has_flag(self, name: str) -> bool:
        return name in self.flags

    def option(self, name: str) -> Optional[str]:
        for k, v in self.options:
            if k == name:
                return v
        return None


@dataclass(frozen=True)
class ScriptRef:
    """ExecStart runs a script; the collector may read it and parse it."""
    path: str


@dataclass
class Endpoint:
    raw: str
    is_remote: bool
    remote: str = ""   # remote name (without ':')
    path: str = ""     # path inside the remote, or local path


@dataclass
class Pair:
    method: str            # bisync | sync | copy | move | mount
    direction: str         # both | to_local | to_remote | mount | remote_to_remote
    remote: str
    remote_path: str
    local_path: str        # local folder / mount point / other remote spec
    local_is_remote: bool = False
    resync_in_command: bool = False
    workdir: Optional[str] = None
    config: Optional[str] = None


# ---------------------------------------------------------------- helpers

def expand_specifiers(text: str, home: str, user: str, instance: Optional[str] = None) -> str:
    def repl(m: "re.Match[str]") -> str:
        c = m.group(1)
        if c == "%":
            return "%"
        if c == "h":
            return home
        if c == "u":
            return user
        if c in "iI" and instance is not None:
            return instance
        return m.group(0)
    return re.sub(r"%(.)", repl, text)


def _split(text: str, shell: bool) -> List[str]:
    try:
        if shell:
            lex = shlex.shlex(text, posix=True, punctuation_chars=";&|")
            lex.whitespace_split = True
            lex.commenters = "#"
            return list(lex)
        return shlex.split(text, posix=True)
    except ValueError:
        return text.split()


def classify_endpoint(arg: str) -> Endpoint:
    if arg.startswith(("/", "~", ".", "$")) or ":" not in arg:
        return Endpoint(raw=arg, is_remote=False, path=arg)
    safe = sanitize_spec(arg)
    if safe.endswith("…") and safe != arg:
        return Endpoint(raw=safe, is_remote=True, remote=safe.rstrip("…").lstrip(":"), path="")
    name, _, path = arg.partition(":")
    return Endpoint(raw=arg, is_remote=True, remote=name, path=path)


def parse_rclone_args(args: Sequence[str]) -> Optional[RcloneCommand]:
    """Parse the tokens after `rclone`. Returns None if no sync subcommand."""
    sub: Optional[str] = None
    positionals: List[str] = []
    flags: List[str] = []
    options: List[Tuple[str, str]] = []
    i = 0
    end_of_opts = False
    while i < len(args):
        a = args[i]
        if not end_of_opts and a == "--":
            end_of_opts = True
        elif not end_of_opts and a.startswith("--"):
            name, eq, value = a[2:].partition("=")
            flags.append("--" + name)
            if not eq and name in VALUE_FLAGS and i + 1 < len(args):
                value = args[i + 1]
                i += 1
                eq = "="
            if eq and name in KEEP_VALUE_FLAGS:
                options.append((name, value))
        elif not end_of_opts and a.startswith("-") and len(a) > 1:
            flags.append(a)
        elif sub is None:
            if a not in SYNC_SUBCOMMANDS:
                return None
            sub = a
        else:
            positionals.append(a)
        i += 1
    if sub is None:
        return None
    return RcloneCommand(sub, tuple(positionals), tuple(flags), tuple(options))


def _is_rclone_token(tok: str) -> bool:
    return os.path.basename(tok) == "rclone"


def find_commands(tokens: Sequence[str]) -> List[object]:
    """Find RcloneCommand / ScriptRef items in a tokenised command line."""
    found: List[object] = []
    segment: List[str] = []
    for tok in list(tokens) + [";"]:
        if tok in SEPARATORS:
            if segment:
                found.extend(_scan_segment(segment))
            segment = []
        else:
            segment.append(tok)
    return found


def _scan_segment(seg: List[str]) -> List[object]:
    # Skip leading VAR=value assignments and wrapper programs (nice -n 19,
    # env, flock -n lock, timeout 1h, ...): jump straight to `rclone`.
    i = 0
    while i < len(seg) and re.match(r"^[A-Za-z_]\w*=", seg[i]):
        i += 1
    if i < len(seg) and os.path.basename(seg[i]) in WRAPPER_PROGRAMS:
        for j in range(i, len(seg)):
            if _is_rclone_token(seg[j]):
                i = j
                break
    seg = seg[i:]
    if not seg:
        return []
    prog = os.path.basename(seg[0])
    if _is_rclone_token(seg[0]):
        cmd = parse_rclone_args(seg[1:])
        return [cmd] if cmd else []
    if prog in SHELLS:
        rest = seg[1:]
        for j, tok in enumerate(rest):
            if tok.startswith("-") and "c" in tok[1:] and j + 1 < len(rest):
                return find_commands(_split(rest[j + 1], shell=True))
        scripts = [t for t in rest if not t.startswith("-")]
        return [ScriptRef(scripts[0])] if scripts else []
    if seg[0].startswith(("/", "~", "./")) and (
        seg[0].endswith(".sh") or "rclone" in seg[0] or "sync" in seg[0]
    ):
        return [ScriptRef(seg[0])]
    if seg[0].endswith(".sh"):
        return [ScriptRef(seg[0])]
    return []


def parse_exec_line(line: str, home: str, user: str, instance: Optional[str] = None) -> List[object]:
    """Parse one ExecStart= value (systemd quoting, specifiers, prefixes)."""
    line = line.strip()
    line = re.sub(r"^[-@+!:]+", "", line)
    line = expand_specifiers(line, home, user, instance)
    return find_commands(_split(line, shell=False))


# ---------------------------------------------------------------- unit files

def _logical_lines(text: str) -> Iterable[str]:
    buf = ""
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.endswith("\\"):
            buf += line[:-1] + " "
            continue
        yield buf + line
        buf = ""
    if buf:
        yield buf


def parse_unit_text(text: str) -> Dict[str, Dict[str, List[str]]]:
    """Parse systemd unit text into {section: {key: [values...]}}.

    An empty assignment (e.g. `ExecStart=`) resets the list, like systemd.
    Several texts (unit + drop-ins) can be concatenated before parsing.
    """
    sections: Dict[str, Dict[str, List[str]]] = {}
    current: Optional[Dict[str, List[str]]] = None
    for line in _logical_lines(text):
        s = line.strip()
        if not s or s.startswith(("#", ";")):
            continue
        if s.startswith("[") and s.endswith("]"):
            current = sections.setdefault(s[1:-1].strip(), {})
            continue
        if current is None or "=" not in s:
            continue
        key, _, value = s.partition("=")
        key, value = key.strip(), value.strip()
        if value == "":
            current[key] = []
        else:
            current.setdefault(key, []).append(value)
    return sections


# ---------------------------------------------------------------- timers

_SPAN_UNITS = {
    "us": 1e-6, "usec": 1e-6, "ms": 1e-3, "msec": 1e-3,
    "s": 1, "sec": 1, "second": 1, "seconds": 1,
    "m": 60, "min": 60, "minute": 60, "minutes": 60,
    "h": 3600, "hr": 3600, "hour": 3600, "hours": 3600,
    "d": 86400, "day": 86400, "days": 86400,
    "w": 604800, "week": 604800, "weeks": 604800,
}


def parse_timespan(text: str) -> Optional[int]:
    """'15min' / '1h 30min' / '900' -> seconds."""
    text = text.strip().lower()
    if not text:
        return None
    if re.fullmatch(r"\d+", text):
        return int(text)
    total = 0.0
    pos = 0
    for m in re.finditer(r"\s*(\d+(?:\.\d+)?)\s*([a-z]+)\s*", text):
        if m.start() != pos or m.group(2) not in _SPAN_UNITS:
            return None
        total += float(m.group(1)) * _SPAN_UNITS[m.group(2)]
        pos = m.end()
    if pos != len(text):
        return None
    return int(total)


_CAL_SHORTHANDS = {
    "minutely": 60, "hourly": 3600, "daily": 86400, "weekly": 604800,
}


def parse_calendar_interval(expr: str) -> Optional[int]:
    """Best-effort interval for common OnCalendar expressions."""
    e = expr.strip().lower()
    if e in _CAL_SHORTHANDS:
        return _CAL_SHORTHANDS[e]
    time_part = e.split()[-1] if e.split() else e
    fields = time_part.split(":")
    if len(fields) < 2:
        return None
    hour, minute = fields[0], fields[1]
    m = re.fullmatch(r"\d+/(\d+)", minute)
    if hour == "*" and m:
        return int(m.group(1)) * 60
    if hour == "*" and minute == "*":
        return 60
    if hour == "*" and re.fullmatch(r"[\d,]+", minute):
        mins = sorted(int(x) for x in minute.split(","))
        if len(mins) == 1:
            return 3600
        gaps = {b - a for a, b in zip(mins, mins[1:])} | {60 - mins[-1] + mins[0]}
        if len(gaps) == 1:
            return gaps.pop() * 60
    h = re.fullmatch(r"\d+/(\d+)", hour)
    if h and re.fullmatch(r"\d+", minute):
        return int(h.group(1)) * 3600
    if re.fullmatch(r"\d+", hour) and re.fullmatch(r"\d+", minute):
        return 86400
    return None


@dataclass
class TimerFile:
    name: str
    unit: str                       # service it triggers
    interval_seconds: Optional[int]
    schedule: str                   # short raw description (OnCalendar etc.)


def parse_timer(name: str, sections: Dict[str, Dict[str, List[str]]]) -> TimerFile:
    t = sections.get("Timer", {})
    unit = (t.get("Unit") or [name.rsplit(".", 1)[0] + ".service"])[-1]
    interval: Optional[int] = None
    schedule = ""
    for key in ("OnUnitActiveSec", "OnUnitInactiveSec"):
        if t.get(key):
            interval = parse_timespan(t[key][-1])
            schedule = f"{key}={t[key][-1]}"
            break
    if interval is None and t.get("OnCalendar"):
        cal = t["OnCalendar"][-1]
        interval = parse_calendar_interval(cal)
        schedule = f"OnCalendar={cal}"
    if not schedule:
        for key in ("OnBootSec", "OnStartupSec", "OnActiveSec"):
            if t.get(key):
                schedule = f"{key}={t[key][-1]}"
                break
    return TimerFile(name=name, unit=unit, interval_seconds=interval, schedule=schedule[:80])


# ---------------------------------------------------------------- cron

_CRON_SPECIAL = {"@reboot": None, "@yearly": 31536000, "@annually": 31536000,
                 "@monthly": 2592000, "@weekly": 604800, "@daily": 86400,
                 "@midnight": 86400, "@hourly": 3600}


@dataclass
class CronLine:
    schedule: str
    interval_seconds: Optional[int]
    command: str


def _cron_interval(fields: List[str]) -> Optional[int]:
    minute, hour = fields[0], fields[1]
    rest_any = all(f == "*" for f in fields[2:5])
    if not rest_any:
        return None
    m = re.fullmatch(r"\*/(\d+)", minute)
    if m and hour == "*":
        return int(m.group(1)) * 60
    if minute == "*" and hour == "*":
        return 60
    if re.fullmatch(r"\d+", minute) and hour == "*":
        return 3600
    h = re.fullmatch(r"\*/(\d+)", hour)
    if re.fullmatch(r"\d+", minute) and h:
        return int(h.group(1)) * 3600
    if re.fullmatch(r"\d+", minute) and re.fullmatch(r"\d+", hour):
        return 86400
    return None


def parse_crontab(text: str) -> List[CronLine]:
    out: List[CronLine] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "rclone" not in line and ".sh" not in line:
            continue
        if re.match(r"^[A-Za-z_]\w*\s*=", line):
            continue  # environment line
        if line.startswith("@"):
            parts = line.split(None, 1)
            if len(parts) < 2:
                continue
            out.append(CronLine(parts[0], _CRON_SPECIAL.get(parts[0]), parts[1]))
            continue
        parts = line.split(None, 5)
        if len(parts) < 6:
            continue
        out.append(CronLine(" ".join(parts[:5]), _cron_interval(parts[:5]), parts[5]))
    return out


# ---------------------------------------------------------------- scripts

_ASSIGN_RE = re.compile(r"^\s*(?:export\s+|local\s+|readonly\s+)?([A-Za-z_]\w*)=(.*)$")
_VAR_RE = re.compile(r"\$\{([A-Za-z_]\w*)(\[@\]|\[\*\])?\}|\$([A-Za-z_]\w*)")


def _expand_vars(text: str, env: Dict[str, object]) -> str:
    def repl(m: "re.Match[str]") -> str:
        name = m.group(1) or m.group(3)
        val = env.get(name)
        if val is None:
            return m.group(0)
        if isinstance(val, list):
            return " ".join(shlex.quote(v) for v in val)
        return str(val)
    return _VAR_RE.sub(repl, text)


def _expand_tilde(tokens: List[str], home: str) -> List[str]:
    return [home + t[1:] if t == "~" or t.startswith("~/") else t for t in tokens]


def parse_script(text: str, home: str, user: str) -> List[RcloneCommand]:
    """Best-effort: find rclone commands in a simple shell script.

    Understands VAR=value, VAR=(a b c) arrays, $VAR/${VAR}, ~ and simple
    `for x in ...; do ... done` loops over literal words or arrays.
    """
    env: Dict[str, object] = {"HOME": home, "USER": user}
    lines = [ln for ln in _logical_lines(text)]
    commands: List[RcloneCommand] = []
    _run_block(lines, env, home, commands, depth=0)
    return commands


def _run_block(lines: List[str], env: Dict[str, object], home: str,
               out: List[RcloneCommand], depth: int) -> None:
    if depth > 4:
        return
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^for\s+([A-Za-z_]\w*)\s+in\s+(.*?)\s*(?:;\s*do\s*(.*))?$", line)
        if m:
            var, words, after = m.group(1), m.group(2), m.group(3)
            if words.endswith(";"):
                words = words[:-1]
            body: List[str] = []
            if after is None:
                # 'do' on its own line
                if i < len(lines) and lines[i].strip() == "do":
                    i += 1
            elif after.strip():
                body.append(after)
            nest = 0
            while i < len(lines):
                s = lines[i].strip()
                i += 1
                if re.match(r"^(for|while|until)\b", s):
                    nest += 1
                ends = re.match(r"^done\b", s) is not None
                inline_end = re.search(r";\s*done\s*$", s) is not None
                if ends or inline_end:
                    if nest == 0:
                        if inline_end:
                            body.append(re.sub(r";\s*done\s*$", "", s))
                        break
                    nest -= 1
                body.append(s)
            words = re.sub(r'"(\$\{[A-Za-z_]\w*\[[@*]\]\})"', r"\1", words)
            items = _split(_expand_vars(words, env), shell=False)
            for item in items[:50]:
                env2 = dict(env)
                env2[var] = item
                _run_block(body, env2, home, out, depth + 1)
            continue
        a = _ASSIGN_RE.match(line)
        if a and not re.search(r"\brclone\s+[a-z]", a.group(2)):
            name, value = a.group(1), a.group(2).strip()
            if value.startswith("(") and value.endswith(")"):
                env[name] = _expand_tilde(_split(_expand_vars(value[1:-1], env), shell=False), home)
            else:
                toks = _split(_expand_vars(value, env), shell=False)
                env[name] = _expand_tilde(toks, home)[0] if len(toks) == 1 else " ".join(toks)
            continue
        if "rclone" not in line:
            continue
        tokens = _expand_tilde(_split(_expand_vars(line, env), shell=True), home)
        for item in find_commands(tokens):
            if isinstance(item, RcloneCommand):
                out.append(item)


# ---------------------------------------------------------------- pairs

def command_to_pairs(cmd: RcloneCommand, home: str) -> List[Pair]:
    pos = [home + p[1:] if p == "~" or p.startswith("~/") else p for p in cmd.positionals]
    if len(pos) < 2:
        return []
    a, b = classify_endpoint(pos[0]), classify_endpoint(pos[1])
    method = {"copyto": "copy", "moveto": "move", "nfsmount": "mount"}.get(cmd.subcommand, cmd.subcommand)
    common = dict(
        resync_in_command=cmd.has_flag("--resync"),
        workdir=cmd.option("workdir"),
        config=cmd.option("config"),
    )

    def mk(remote_ep: Endpoint, other: Endpoint, direction: str) -> Pair:
        return Pair(
            method=method,
            direction=direction,
            remote=remote_ep.remote,
            remote_path=remote_ep.path,
            local_path=other.raw if other.is_remote else other.path,
            local_is_remote=other.is_remote,
            **common,
        )

    if method == "mount":
        if a.is_remote:
            return [mk(a, b, "mount")]
        return []
    if a.is_remote and b.is_remote:
        return [mk(a, b, "remote_to_remote" if method != "bisync" else "both")]
    if a.is_remote:
        return [mk(a, b, "both" if method == "bisync" else "to_local")]
    if b.is_remote:
        return [mk(b, a, "both" if method == "bisync" else "to_remote")]
    return []


# ---------------------------------------------------------------- bisync state

def _canonical(spec: str) -> str:
    """Approximate rclone bisync's canonical session-name part."""
    s = spec.rstrip("/")
    s = re.sub(r"[\s\\/:?*]", "_", s)
    return s.strip("_")


def bisync_session_names(path1: str, path2: str) -> List[str]:
    a, b = _canonical(path1), _canonical(path2)
    return [f"{a}..{b}", f"{b}..{a}"]


def bisync_listings_present(file_names: Iterable[str], path1: str, path2: str) -> bool:
    """True if both .path1.lst and .path2.lst exist for this pair."""
    names = {n.lower() for n in file_names}
    for session in bisync_session_names(path1, path2):
        s = session.lower()
        if f"{s}.path1.lst" in names and f"{s}.path2.lst" in names:
            return True
    return False


# ---------------------------------------------------------------- journal

JOURNAL_PATTERNS = [
    ("safety_abort", re.compile(r"safety abort|too many deletes|max-delete", re.I)),
    ("invalid_grant", re.compile(r"invalid_grant|token.*expired|couldn't fetch token", re.I)),
    ("needs_resync", re.compile(r"must run --resync|cannot find prior path[12] listings|bisync aborted", re.I)),
    ("dns", re.compile(r"no such host|temporary failure in name resolution|dial tcp|"
                       r"network is unreachable|server misbehaving|i/o timeout", re.I)),
]
_SECRETISH = re.compile(r"(access_token|refresh_token|client_secret|password|\"token\")", re.I)
_JOURNAL_PREFIX = re.compile(r"^\w{3} \d{1,2} [\d:]{8} \S+ [^:]+: ")


def classify_journal(lines: Iterable[str]) -> Tuple[Optional[str], List[str]]:
    """Return (error kind, up to 3 meaningful, secret-free lines)."""
    kind: Optional[str] = None
    picked: List[str] = []
    errors: List[str] = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("--"):
            continue
        if _SECRETISH.search(line):
            continue
        msg = _JOURNAL_PREFIX.sub("", line)[:160]
        for k, rx in JOURNAL_PATTERNS:
            if rx.search(line):
                if kind is None:
                    kind = k
                picked.append(msg)
                break
        else:
            if re.search(r"\b(error|failed|critical)\b", line, re.I):
                errors.append(msg)
    return kind, (picked or errors)[-3:]
