import subprocess

import pytest

from rclone_report.runner import CommandNotAllowed, Runner, check_allowed

ALLOWED = [
    ["rclone", "version"],
    ["/usr/bin/rclone", "version"],
    ["rclone", "config", "file"],
    ["rclone", "listremotes", "--long"],
    ["systemctl", "--user", "show", "rclone-bisync.service", "--property=Result,ExecMainStatus"],
    ["systemctl", "--user", "cat", "rclone-bisync.service"],
    ["systemctl", "--user", "list-timers", "--all", "--no-pager"],
    ["systemctl", "--user", "list-unit-files", "--type=timer", "--no-legend"],
    ["systemctl", "show", "rclone@gdrive.service", "-p", "ExecStart"],
    ["crontab", "-l"],
    ["journalctl", "--user", "-u", "rclone-bisync.service", "-n", "20", "--no-pager"],
]

FORBIDDEN = [
    [],
    ["rclone"],
    ["rclone", "sync", "gdrive:", "/tmp/x"],
    ["rclone", "bisync", "gdrive:", "/tmp/x"],
    ["rclone", "copy", "a:", "b"],
    ["rclone", "delete", "gdrive:x"],
    ["rclone", "config"],
    ["rclone", "config", "show"],
    ["rclone", "config", "dump"],
    ["rclone", "config", "reconnect", "gdrive:"],
    ["rclone", "lsd", "gdrive:", "--max-depth", "0"],  # network not allowed by default
    ["/usr/bin/evil", "version"],
    ["systemctl", "--user", "start", "x.service"],
    ["systemctl", "--user", "enable", "--now", "x.timer"],
    ["systemctl", "--user", "daemon-reload"],
    ["systemctl", "start", "x.service"],
    ["systemctl", "cat", "x.service"],
    ["systemctl", "--user", "show", "x.service", "--now"],
    ["systemctl", "--user", "show", "x.service;rm -rf ~"],
    ["crontab", "-e"],
    ["crontab", "-r"],
    ["crontab", "-l", "-u", "root"],
    ["journalctl", "--user", "-u", "x.service", "-n", "1000", "--no-pager"],
    ["journalctl", "--vacuum-time=1s"],
    ["sh", "-c", "rclone version"],
    ["bash", "-c", "echo hi"],
    ["rm", "-rf", "/"],
]


@pytest.mark.parametrize("argv", ALLOWED)
def test_allowed_commands_pass(argv):
    check_allowed(argv)


@pytest.mark.parametrize("argv", FORBIDDEN)
def test_forbidden_commands_raise(argv):
    with pytest.raises(CommandNotAllowed):
        check_allowed(argv)


def test_online_lsd_only_with_flag():
    argv = ["rclone", "lsd", "gdrive:Linux_Kompyuter", "--max-depth", "0"]
    with pytest.raises(CommandNotAllowed):
        check_allowed(argv)
    check_allowed(argv, allow_network=True)
    with pytest.raises(CommandNotAllowed):
        check_allowed(["rclone", "lsd", "--config=/x", "--max-depth", "0"], allow_network=True)


def test_runner_checks_before_executing():
    calls = []

    def fake(argv, **kw):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "ok", "")

    r = Runner(executor=fake)
    with pytest.raises(CommandNotAllowed):
        r.run(["rclone", "sync", "a:", "b"])
    assert calls == []


def test_runner_uses_safe_options():
    seen = {}

    def fake(argv, **kw):
        seen.update(kw)
        return subprocess.CompletedProcess(argv, 0, "rclone v1.68.0\n", "")

    res = Runner(executor=fake, environ={"HOME": "/fake"}).run(["rclone", "version"])
    assert res.ok and res.stdout.startswith("rclone v1.68")
    assert seen["shell"] is False
    assert seen["stdin"] == subprocess.DEVNULL
    assert seen["timeout"] == 5.0
    assert seen["env"]["RCLONE_ASK_PASSWORD"] == "false"


@pytest.mark.parametrize(
    "exc,error",
    [
        (FileNotFoundError(), "not_found"),
        (subprocess.TimeoutExpired(["rclone"], 5), "timeout"),
        (PermissionError(), "os_error: PermissionError"),
    ],
)
def test_runner_never_crashes(exc, error):
    def fake(argv, **kw):
        raise exc

    res = Runner(executor=fake).run(["rclone", "version"])
    assert not res.ok and res.error == error
