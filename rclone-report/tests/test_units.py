import pytest

from rclone_report.units import (
    RcloneCommand,
    ScriptRef,
    bisync_listings_present,
    classify_journal,
    command_to_pairs,
    parse_calendar_interval,
    parse_crontab,
    parse_exec_line,
    parse_script,
    parse_timer,
    parse_timespan,
    parse_unit_text,
)

HOME = "/home/ali"


def one(line):
    [c] = parse_exec_line(line, HOME, "ali")
    return c


def test_basic_bisync_with_home_specifier_and_quotes():
    c = one('/usr/bin/rclone bisync "gdrive:Linux_Kompyuter/My Docs" "%h/My Docs" --verbose')
    assert c.subcommand == "bisync"
    assert c.positionals == ("gdrive:Linux_Kompyuter/My Docs", "/home/ali/My Docs")


def test_flags_before_and_after_and_values_skipped():
    c = one("rclone --config /home/ali/.config/rclone/other.conf -v bisync "
            "--max-delete 50 --workdir /tmp/wd gdrive:A /home/ali/A "
            "--exclude-from /home/ali/excl.txt --resync --log-file=/home/ali/log.txt")
    assert c.positionals == ("gdrive:A", "/home/ali/A")
    assert c.has_flag("--resync") and c.has_flag("-v")
    assert c.option("config") == "/home/ali/.config/rclone/other.conf"
    assert c.option("workdir") == "/tmp/wd"


def test_secret_flag_values_are_not_kept():
    c = one("rclone sync gdrive:A /home/ali/A --drive-client-secret SECRET123 "
            "--drive-token=TOKEN123")
    assert c.positionals == ("gdrive:A", "/home/ali/A")
    assert "SECRET123" not in repr(c) and "TOKEN123" not in repr(c)


def test_exec_prefixes_and_wrappers():
    c = one("-/usr/bin/nice -n 19 /usr/bin/rclone copy gdrive:B /home/ali/B")
    assert c.subcommand == "copy"
    c = one("/usr/bin/flock -n /tmp/lock /usr/bin/rclone sync /home/ali/C gdrive:C")
    assert c.positionals == ("/home/ali/C", "gdrive:C")


def test_shell_c():
    cmds = parse_exec_line(
        '/bin/bash -c "rclone bisync gdrive:A %h/A && rclone bisync gdrive:B %h/B"', HOME, "ali")
    assert [c.positionals[1] for c in cmds] == ["/home/ali/A", "/home/ali/B"]


def test_script_reference():
    assert parse_exec_line("%h/bin/rclone-sync.sh", HOME, "ali") == [
        ScriptRef("/home/ali/bin/rclone-sync.sh")]
    assert parse_exec_line("/bin/bash %h/bin/run.sh", HOME, "ali") == [
        ScriptRef("/home/ali/bin/run.sh")]


def test_non_rclone_and_other_subcommands_ignored():
    assert parse_exec_line("/usr/bin/echo hi", HOME, "ali") == []
    assert parse_exec_line("rclone version", HOME, "ali") == []
    assert parse_exec_line("rclone lsd gdrive:", HOME, "ali") == []


def test_template_instance():
    [c] = parse_exec_line("rclone mount %i: %h/mnt/%i", HOME, "ali", instance="gdrive")
    assert c.positionals == ("gdrive:", "/home/ali/mnt/gdrive")


def test_unit_parsing_multiple_execstart_and_reset():
    text = (
        "[Service]\nExecStart=rclone sync a:1 /x/1\nExecStart=rclone sync a:2 \\\n  /x/2\n"
        "# dropin\n[Service]\nExecStart=\nExecStart=rclone sync a:3 /x/3\n"
        "ExecStart=rclone sync a:4 /x/4\n"
    )
    s = parse_unit_text(text)
    assert s["Service"]["ExecStart"] == ["rclone sync a:3 /x/3", "rclone sync a:4 /x/4"]
    s = parse_unit_text(text.split("# dropin")[0])
    assert s["Service"]["ExecStart"][1] == "rclone sync a:2    /x/2"


@pytest.mark.parametrize("method,args,direction,remote_path,local", [
    ("bisync", ("gdrive:A", "/h/A"), "both", "A", "/h/A"),
    ("bisync", ("/h/A", "gdrive:A"), "both", "A", "/h/A"),
    ("sync", ("gdrive:A", "/h/A"), "to_local", "A", "/h/A"),
    ("copy", ("/h/A", "gdrive:A"), "to_remote", "A", "/h/A"),
    ("move", ("/h/A", "gdrive:A"), "to_remote", "A", "/h/A"),
    ("mount", ("gdrive:", "/h/mnt"), "mount", "", "/h/mnt"),
    ("sync", ("gdrive:A", "dropbox:B"), "remote_to_remote", "A", "dropbox:B"),
])
def test_pairs(method, args, direction, remote_path, local):
    [p] = command_to_pairs(RcloneCommand(method, args), "/h")
    assert (p.method, p.direction, p.remote, p.remote_path, p.local_path) == (
        method, direction, "gdrive", remote_path, local)


def test_pairs_tilde_and_copyto():
    [p] = command_to_pairs(RcloneCommand("copyto", ("~/a.txt", "gdrive:a.txt")), "/h")
    assert p.method == "copy" and p.local_path == "/h/a.txt"


@pytest.mark.parametrize("text,seconds", [
    ("15min", 900), ("15m", 900), ("1h 30min", 5400), ("900", 900), ("2 h", 7200),
    ("1d", 86400), ("bogus", None), ("", None),
])
def test_timespan(text, seconds):
    assert parse_timespan(text) == seconds


@pytest.mark.parametrize("expr,seconds", [
    ("hourly", 3600), ("daily", 86400), ("*:0/15", 900), ("*-*-* *:00/15:00", 900),
    ("*:0,15,30,45", 900), ("*:*", 60), ("*-*-* 03:00:00", 86400), ("*-*-* 0/2:00", 7200),
    ("Mon *-*-* 10:00", 86400), ("weird", None),
])
def test_calendar(expr, seconds):
    assert parse_calendar_interval(expr) == seconds


def test_timer_file():
    s = parse_unit_text("[Timer]\nOnBootSec=2min\nOnUnitActiveSec=15min\n")
    t = parse_timer("rclone-bisync.timer", s)
    assert (t.unit, t.interval_seconds) == ("rclone-bisync.service", 900)
    s = parse_unit_text("[Timer]\nOnCalendar=*:0/30\nUnit=other.service\n")
    t = parse_timer("x.timer", s)
    assert (t.unit, t.interval_seconds) == ("other.service", 1800)


def test_crontab():
    text = ("# m h dom mon dow command\nMAILTO=\"\"\n"
            "*/15 * * * * /usr/bin/rclone bisync gdrive:A /home/ali/A\n"
            "@daily rclone sync /home/ali/B gdrive:B\n"
            "0 3 * * * /usr/bin/backup-something\n")
    lines = parse_crontab(text)
    assert [(c.schedule, c.interval_seconds) for c in lines] == [
        ("*/15 * * * *", 900), ("@daily", 86400)]


def test_script_with_loop_and_vars():
    script = """#!/bin/bash
set -euo pipefail
REMOTE="gdrive:Linux_Kompyuter"
FOLDERS=(Documents Pictures Videos)
for d in "${FOLDERS[@]}"; do
    rclone bisync "$REMOTE/$d" "$HOME/$d" --verbose \\
        --max-delete 50
done
for x in Kerakli_hujjatlar
do
  /usr/bin/rclone bisync "$REMOTE/$x" ~/$x
done
rclone copy ~/notes.txt "$REMOTE/notes" # comment
"""
    cmds = parse_script(script, HOME, "ali")
    assert [c.positionals for c in cmds] == [
        ("gdrive:Linux_Kompyuter/Documents", "/home/ali/Documents"),
        ("gdrive:Linux_Kompyuter/Pictures", "/home/ali/Pictures"),
        ("gdrive:Linux_Kompyuter/Videos", "/home/ali/Videos"),
        ("gdrive:Linux_Kompyuter/Kerakli_hujjatlar", "/home/ali/Kerakli_hujjatlar"),
        ("/home/ali/notes.txt", "gdrive:Linux_Kompyuter/notes"),
    ]


def test_bisync_listing_names():
    names = ["gdrive_Linux_Kompyuter_Documents..home_ali_Documents.path1.lst",
             "gdrive_Linux_Kompyuter_Documents..home_ali_Documents.path2.lst",
             "gdrive_Linux_Kompyuter_Videos..home_ali_Videos.path1.lst"]
    assert bisync_listings_present(names, "gdrive:Linux_Kompyuter/Documents", "/home/ali/Documents")
    assert not bisync_listings_present(names, "gdrive:Linux_Kompyuter/Videos", "/home/ali/Videos")
    assert not bisync_listings_present([], "gdrive:A", "/home/ali/A")


@pytest.mark.parametrize("line,kind", [
    ("Dec 04 16:28:01 pc rclone[1]: ERROR : Safety abort: too many deletes (>50%)", "safety_abort"),
    ("Dec 04 16:28:01 pc rclone[1]: Failed to create file system: oauth2: \"invalid_grant\"", "invalid_grant"),
    ("Dec 04 16:28:01 pc rclone[1]: dial tcp: lookup www.googleapis.com: no such host", "dns"),
    ("Dec 04 16:28:01 pc rclone[1]: Bisync aborted. Must run --resync to recover.", "needs_resync"),
    ("Dec 04 16:28:01 pc rclone[1]: ERROR : something odd happened", None),
])
def test_journal_classification(line, kind):
    k, picked = classify_journal(["Dec 04 16:28:00 pc systemd[1]: Starting x...", line])
    assert k == kind
    assert picked and not picked[-1].startswith("Dec 04")


def test_journal_drops_secret_lines():
    k, picked = classify_journal(['{"access_token":"TOKEN123"} invalid_grant'])
    assert picked == [] and k is None
