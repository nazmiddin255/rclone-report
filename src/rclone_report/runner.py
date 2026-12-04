"""The ONLY place in rclone-report that runs external commands.

Every command is checked against a strict allowlist before it runs.
Commands always run with shell=False, no stdin and a short timeout.
Anything not on the allowlist raises CommandNotAllowed, even in tests
(tests replace the executor, never the check).
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from typing import Callable, Mapping, Optional, Sequence

DEFAULT_TIMEOUT = 5.0
ONLINE_TIMEOUT = 15.0

# Unit names: letters, digits and the punctuation systemd uses in unit names.
_UNIT_RE = re.compile(r"^[A-Za-z0-9@._:\\-]+$")
# rclone remote spec for `lsd`: "name:" or "name:path" (never an option).
_REMOTE_RE = re.compile(r"^[A-Za-z0-9_.@+ -]+:[^\x00\n]*$")

_SYSTEMCTL_USER_VERBS = {"show", "cat", "list-timers", "list-unit-files"}
_SYSTEMCTL_SYSTEM_VERBS = {"show"}

# Options that are harmless for the read-only systemctl verbs above.
_SYSTEMCTL_FLAGS_EXACT = {
    "--no-pager", "--all", "-a", "--value", "--plain", "--no-legend", "--full",
}
_SYSTEMCTL_FLAGS_PREFIX = ("--property=", "--type=", "--state=", "--output=")


class CommandNotAllowed(Exception):
    """Raised when code tries to run a command outside the allowlist."""


@dataclass(frozen=True)
class CommandResult:
    argv: tuple
    returncode: Optional[int]  # None if the command could not run / timed out
    stdout: str
    stderr: str
    error: Optional[str] = None  # "not_found", "timeout", "os_error: ..."

    @property
    def ok(self) -> bool:
        return self.error is None and self.returncode == 0


def _is_rclone(prog: str) -> bool:
    return prog == "rclone" or (os.path.isabs(prog) and os.path.basename(prog) == "rclone")


def _systemctl_args_ok(args: Sequence[str]) -> bool:
    for a in args:
        if a in _SYSTEMCTL_FLAGS_EXACT or a.startswith(_SYSTEMCTL_FLAGS_PREFIX):
            continue
        if a == "-p":  # value follows; checked as a plain token below
            continue
        if a.startswith("-"):
            return False
        if not (_UNIT_RE.match(a) or "*" in a and _UNIT_RE.match(a.replace("*", "x"))):
            return False
    return True


def check_allowed(argv: Sequence[str], allow_network: bool = False) -> None:
    """Raise CommandNotAllowed unless argv is on the allowlist."""
    if not argv or not all(isinstance(a, str) for a in argv):
        raise CommandNotAllowed(f"invalid argv: {argv!r}")
    prog, args = argv[0], list(argv[1:])

    if _is_rclone(prog):
        if args in (["version"], ["config", "file"], ["listremotes", "--long"]):
            return
        if (
            allow_network
            and len(args) == 4
            and args[0] == "lsd"
            and _REMOTE_RE.match(args[1])
            and not args[1].startswith("-")
            and args[2:] == ["--max-depth", "0"]
        ):
            return
        raise CommandNotAllowed(f"rclone command not allowed: {list(argv)!r}")

    if prog == "systemctl":
        if args[:1] == ["--user"] and len(args) >= 2 and args[1] in _SYSTEMCTL_USER_VERBS:
            if _systemctl_args_ok(args[2:]):
                return
        elif args[:1] and args[0] in _SYSTEMCTL_SYSTEM_VERBS:
            if _systemctl_args_ok(args[1:]):
                return
        raise CommandNotAllowed(f"systemctl command not allowed: {list(argv)!r}")

    if prog == "crontab" and args == ["-l"]:
        return

    if prog == "journalctl":
        # Exactly: journalctl --user -u <unit> -n <1..20> --no-pager
        if (
            len(args) == 6
            and args[0] == "--user"
            and args[1] == "-u"
            and _UNIT_RE.match(args[2])
            and args[3] == "-n"
            and args[4].isdigit()
            and 1 <= int(args[4]) <= 20
            and args[5] == "--no-pager"
        ):
            return
        raise CommandNotAllowed(f"journalctl command not allowed: {list(argv)!r}")

    raise CommandNotAllowed(f"command not allowed: {list(argv)!r}")


def _safe_env(base: Mapping[str, str]) -> dict:
    env = dict(base)
    # Stable, parseable output; never let rclone stop and ask for a password.
    env["LC_ALL"] = "C.UTF-8"
    env["LANG"] = "C.UTF-8"
    env["RCLONE_ASK_PASSWORD"] = "false"
    env["SYSTEMD_PAGER"] = ""
    env["PAGER"] = "cat"
    return env


Executor = Callable[..., "subprocess.CompletedProcess"]


class Runner:
    """Runs allowlisted commands. Tests pass a fake `executor`."""

    def __init__(
        self,
        executor: Optional[Executor] = None,
        allow_network: bool = False,
        environ: Optional[Mapping[str, str]] = None,
    ) -> None:
        self._executor = executor or subprocess.run
        self.allow_network = allow_network
        self._environ = os.environ if environ is None else environ

    def run(self, argv: Sequence[str], timeout: float = DEFAULT_TIMEOUT) -> CommandResult:
        check_allowed(argv, allow_network=self.allow_network)
        argv_t = tuple(argv)
        try:
            cp = self._executor(
                list(argv),
                shell=False,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                env=_safe_env(self._environ),
                check=False,
            )
        except FileNotFoundError:
            return CommandResult(argv_t, None, "", "", error="not_found")
        except subprocess.TimeoutExpired:
            return CommandResult(argv_t, None, "", "", error="timeout")
        except OSError as exc:
            return CommandResult(argv_t, None, "", "", error=f"os_error: {exc.__class__.__name__}")
        return CommandResult(argv_t, cp.returncode, cp.stdout or "", cp.stderr or "")
