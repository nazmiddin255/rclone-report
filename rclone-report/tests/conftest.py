"""Fake machine for tests: fake home, fake config, fake command outputs.

No test touches the real home, the real rclone config or real systemd.
"""

import subprocess
from pathlib import Path

try:
    import pytest
except ImportError:  # scripts run under a Python without pytest
    pytest = None

from rclone_report.collect import Host
from rclone_report.runner import Runner

DRIVE_OWN_ID = """\
[gdrive]
type = drive
client_id = 1234-abc.apps.googleusercontent.com
client_secret = SECRET123
scope = drive
token = {"access_token":"TOKEN123","token_type":"Bearer","refresh_token":"REFRESH123","expiry":"2026-12-04T17:00:00+05:00"}
team_drive =
"""

DRIVE_SHARED_KEY = """\
[gdrive]
type = drive
scope = drive
token = {"access_token":"TOKEN123","refresh_token":"REFRESH123"}
"""

PAIR_FOLDERS = ["Documents", "Pictures", "Videos", "Kerakli_hujjatlar", "Desktop/Kerakli_buyruqlar"]


class FakeSystem:
    def __init__(self, tmp_path: Path):
        self.root = tmp_path
        self.home = tmp_path / "home" / "ali"
        self.home.mkdir(parents=True)
        self.etc_units = tmp_path / "etc" / "systemd" / "system"
        self.proc = tmp_path / "proc"
        self.proc.mkdir()
        self.bin = tmp_path / "usr" / "bin"
        self.bin.mkdir(parents=True)
        self.rclone_installed = True
        self.show = {}          # (user_scope, unit) -> {prop: value}
        self.journal = {}       # unit -> text
        self.crontab = None     # text or None (= no crontab)
        self.lsd = {}           # "remote:path" -> (rc, stderr)
        self.calls = []
        self.environ = {"HOME": str(self.home), "PATH": str(self.bin), "LANG": "en_US.UTF-8"}
        self._make_rclone_binary()

    # ---------------------------------------------------------- building
    def _make_rclone_binary(self):
        exe = self.bin / "rclone"
        exe.write_text("#!/bin/false\n")
        exe.chmod(0o755)

    def remove_rclone(self):
        self.rclone_installed = False
        (self.bin / "rclone").unlink()

    def write(self, rel: str, text: str) -> Path:
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def config(self, text: str) -> Path:
        return self.write(".config/rclone/rclone.conf", text)

    def user_unit(self, name: str, text: str) -> Path:
        return self.write(f".config/systemd/user/{name}", text)

    def system_unit(self, name: str, text: str) -> Path:
        self.etc_units.mkdir(parents=True, exist_ok=True)
        p = self.etc_units / name
        p.write_text(text)
        return p

    def folders(self, *rels):
        for r in rels:
            (self.home / r).mkdir(parents=True, exist_ok=True)

    def bisync_listings(self, remote_spec: str, local: str):
        from rclone_report.units import bisync_session_names
        d = self.home / ".cache" / "rclone" / "bisync"
        d.mkdir(parents=True, exist_ok=True)
        session = bisync_session_names(remote_spec, local)[0]
        for suffix in (".path1.lst", ".path2.lst"):
            (d / (session + suffix)).write_text("# fake listing\n")

    def process(self, pid: int, argv):
        d = self.proc / str(pid)
        d.mkdir()
        (d / "cmdline").write_bytes(b"\0".join(a.encode() for a in argv) + b"\0")

    def set_show(self, unit: str, user: bool = True, **props):
        self.show[(user, unit)] = props

    # ---------------------------------------------------------- fake commands
    def executor(self, argv, **kw):
        self.calls.append(list(argv))
        cp = lambda rc, out="", err="": subprocess.CompletedProcess(argv, rc, out, err)  # noqa: E731
        prog = argv[0]
        if prog.endswith("rclone"):
            if not self.rclone_installed:
                raise FileNotFoundError(prog)
            if argv[1:] == ["version"]:
                return cp(0, "rclone v1.68.2\n- os/version: debian 13\n- go/version: go1.23\n")
            if argv[1:] == ["config", "file"]:
                return cp(0, "Configuration file is stored at:\n"
                             f"{self.home}/.config/rclone/rclone.conf\n")
            if argv[1:] == ["listremotes", "--long"]:
                return cp(0, "")
            if argv[1] == "lsd":
                rc, err = self.lsd.get(argv[2], (0, ""))
                return cp(rc, "", err)
        if prog == "systemctl":
            user = argv[1] == "--user"
            rest = argv[2:] if user else argv[1:]
            if rest[0] == "show":
                unit = rest[1]
                props_req = rest[2].split("=", 1)[1].split(",")
                props = self.show.get((user, unit), {})
                return cp(0, "".join(f"{p}={props.get(p, '')}\n" for p in props_req))
            return cp(0, "")
        if prog == "crontab":
            if self.crontab is None:
                return cp(1, "", "no crontab for ali\n")
            return cp(0, self.crontab)
        if prog == "journalctl":
            return cp(0, self.journal.get(argv[3], "-- No entries --\n"))
        raise AssertionError(f"unexpected command {argv}")

    def host(self, allow_network=False, check_system_units=True) -> Host:
        return Host(
            home=self.home,
            environ=self.environ,
            runner=Runner(executor=self.executor, allow_network=allow_network, environ=self.environ),
            user="ali",
            hostname="pc",
            proc_root=self.proc,
            system_unit_dirs=[self.etc_units],
            system_dirs_root=self.root,
            check_system_units=check_system_units,
        )

    # ---------------------------------------------------------- ready setups
    def author_setup(self, folders=PAIR_FOLDERS, timer=True, timer_enabled=True,
                     resynced=True, result="success"):
        """Drive remote + one bisync service with N ExecStart lines + timer."""
        self.config(DRIVE_OWN_ID)
        lines = []
        for f in folders:
            name = f.split("/")[-1]
            lines.append(f'ExecStart=/usr/bin/rclone bisync "gdrive:Linux_Kompyuter/{name}" '
                         f'"%h/{f}" --verbose --max-delete 50')
            (self.home / f).mkdir(parents=True, exist_ok=True)
            if resynced:
                self.bisync_listings(f"gdrive:Linux_Kompyuter/{name}", str(self.home / f))
        self.user_unit("rclone-bisync.service",
                       "[Unit]\nDescription=rclone bisync\n\n[Service]\nType=oneshot\n"
                       + "\n".join(lines) + "\n")
        if timer:
            self.user_unit("rclone-bisync.timer",
                           "[Unit]\nDescription=every 15 min\n\n[Timer]\nOnBootSec=2min\n"
                           "OnUnitActiveSec=15min\nPersistent=true\n\n[Install]\n"
                           "WantedBy=timers.target\n")
            self.set_show("rclone-bisync.timer",
                          UnitFileState="enabled" if timer_enabled else "disabled",
                          ActiveState="active" if timer_enabled else "inactive",
                          NextElapseUSecRealtime="Fri 2026-12-04 16:43:00 +05" if timer_enabled else "",
                          LastTriggerUSec="Fri 2026-12-04 16:28:00 +05")
        failed = result != "success"
        self.set_show("rclone-bisync.service",
                      Result=result,
                      ExecMainStatus="1" if failed else "0",
                      ActiveState="failed" if failed else "inactive",
                      ExecMainStartTimestamp="Fri 2026-12-04 16:28:00 +05")
        return self


if pytest is not None:
    @pytest.fixture
    def fs(tmp_path):
        return FakeSystem(tmp_path)
