import hashlib
import json
import os

import pytest

from rclone_report.collect import collect
from rclone_report.i18n import EN
from rclone_report.runner import CommandNotAllowed, check_allowed

from conftest import DRIVE_OWN_ID, DRIVE_SHARED_KEY, PAIR_FOLDERS


def codes(report, level=None):
    return [i.code for i in report.issues if level is None or i.level == level]


# ------------------------------------------------------------------ rclone / config

def test_rclone_missing(fs):
    fs.remove_rclone()
    r = collect(fs.host())
    assert not r.rclone_installed
    assert r.status == "PROBLEM" and r.exit_code == 2
    assert "rclone_missing" in codes(r, "problem")


def test_rclone_missing_but_snap_present(fs):
    fs.remove_rclone()
    (fs.root / "snap/bin").mkdir(parents=True)
    (fs.root / "snap/bin/rclone").write_text("")
    r = collect(fs.host())
    assert r.rclone_kind == "snap"


def test_no_config(fs):
    r = collect(fs.host())
    assert r.rclone_installed and r.rclone_version == "1.68.2"
    assert r.config_state == "missing"
    assert r.status == "NOT CONNECTED" and r.exit_code == 2


def test_empty_config(fs):
    fs.config("")
    r = collect(fs.host())
    assert r.config_state == "empty" and r.status == "NOT CONNECTED"


def test_rclone_config_env_var_wins(fs):
    other = fs.write("elsewhere/my.conf", DRIVE_OWN_ID)
    fs.environ["RCLONE_CONFIG"] = str(other)
    r = collect(fs.host())
    assert r.config_path == str(other) and r.remotes[0].name == "gdrive"
    assert ["rclone", "config", "file"] not in fs.calls


def test_encrypted_config_still_shows_jobs(fs):
    fs.author_setup()
    fs.config("# Encrypted rclone configuration File\n\nRCLONE_ENCRYPT_V0:\nXYZ\n")
    r = collect(fs.host())
    assert r.config_state == "encrypted" and r.remotes == []
    assert len(r.jobs) == 1 and len(r.jobs[0].pairs) == 5
    assert "config_encrypted" in codes(r, "warn")
    assert "remote_unknown" not in codes(r)
    assert r.status == "WARN"


# ------------------------------------------------------------------ remotes

def test_drive_own_client_id(fs):
    fs.config(DRIVE_OWN_ID)
    r = collect(fs.host())
    [g] = r.remotes
    assert (g.own_client_id, g.authorised, g.type_name) == (True, True, "Google Drive")
    assert "no_client_id" not in codes(r)


def test_drive_shared_key_warns(fs):
    fs.config(DRIVE_SHARED_KEY)
    r = collect(fs.host())
    assert r.remotes[0].own_client_id is False
    assert "no_client_id" in codes(r, "warn") and r.status == "WARN"


def test_token_missing_is_problem(fs):
    fs.config("[gdrive]\ntype = drive\nclient_id = x\n")
    r = collect(fs.host())
    assert "token_missing" in codes(r, "problem") and r.status == "PROBLEM"


def test_crypt_and_alias(fs):
    fs.config(DRIVE_OWN_ID + "[safe]\ntype = crypt\nremote = gdrive:enc\npassword = SECRET123\n"
              "[docs]\ntype = alias\nremote = gdrive:Docs\n")
    r = collect(fs.host())
    by = {x.name: x for x in r.remotes}
    assert by["safe"].wraps == ["gdrive:enc"] and by["safe"].authorised is None
    assert by["docs"].wraps == ["gdrive:Docs"]


# ------------------------------------------------------------------ bisync jobs

def test_author_setup_five_pairs_all_good(fs):
    fs.author_setup()
    r = collect(fs.host())
    [job] = r.jobs
    assert job.method == "bisync" and job.source == "systemd-user"
    assert [p.remote_path for p in job.pairs] == [
        "Linux_Kompyuter/Documents", "Linux_Kompyuter/Pictures", "Linux_Kompyuter/Videos",
        "Linux_Kompyuter/Kerakli_hujjatlar", "Linux_Kompyuter/Kerakli_buyruqlar"]
    assert all(p.local_exists and p.first_sync_done and p.ok for p in job.pairs)
    assert job.pairs[4].local_path == str(fs.home / "Desktop/Kerakli_buyruqlar")
    t = job.timer
    assert (t.enabled, t.active, t.interval_seconds, t.next_run) == (
        True, True, 900, "2026-12-04 16:43")
    assert job.service.last_outcome == "success"
    assert r.status == "OK" and r.exit_code == 0
    assert codes(r, "warn") == [] and codes(r, "problem") == []


def test_bisync_one_pair(fs):
    fs.author_setup(folders=["Documents"])
    r = collect(fs.host())
    assert len(r.jobs[0].pairs) == 1 and r.status == "OK"


def test_script_based_setup(fs):
    fs.config(DRIVE_OWN_ID)
    fs.folders(*PAIR_FOLDERS)
    fs.write("bin/sync.sh", "#!/bin/bash\nR=gdrive:Linux_Kompyuter\n"
             "for d in Documents Pictures Videos Kerakli_hujjatlar; do\n"
             '  rclone bisync "$R/$d" "$HOME/$d" --resync-mode newer\ndone\n'
             'rclone bisync "$R/Kerakli_buyruqlar" ~/Desktop/Kerakli_buyruqlar\n')
    fs.user_unit("rclone-sync.service", "[Service]\nExecStart=%h/bin/sync.sh\n")
    r = collect(fs.host())
    assert len(r.jobs[0].pairs) == 5


def test_timer_missing(fs):
    fs.author_setup(timer=False)
    r = collect(fs.host())
    assert r.jobs[0].timer is None
    assert "no_timer_warn" in codes(r, "warn") and r.status == "WARN"


def test_timer_disabled(fs):
    fs.author_setup(timer_enabled=False)
    r = collect(fs.host())
    assert r.jobs[0].timer.enabled is False
    assert "timer_disabled_warn" in codes(r, "warn")


def test_first_resync_not_done(fs):
    fs.author_setup(resynced=False)
    r = collect(fs.host())
    assert all(p.first_sync_done is False for p in r.jobs[0].pairs)
    assert "first_sync_missing" in codes(r, "warn") and r.status == "WARN"


def test_local_folder_missing(fs):
    fs.author_setup()
    (fs.home / "Videos").rmdir()
    r = collect(fs.host())
    vids = [p for p in r.jobs[0].pairs if p.local_path.endswith("/Videos")][0]
    assert vids.local_exists is False and vids.ok is False
    assert "local_missing" in codes(r, "problem") and r.status == "PROBLEM"


def test_service_failed_safety_abort(fs):
    fs.author_setup(result="exit-code")
    fs.journal["rclone-bisync.service"] = (
        "Dec 04 16:28:00 pc systemd[900]: Starting rclone bisync...\n"
        "Dec 04 16:28:05 pc rclone[1234]: ERROR : Safety abort: too many deletes (>50%, 120 of 200)\n"
        "Dec 04 16:28:05 pc systemd[900]: rclone-bisync.service: Failed with result 'exit-code'.\n")
    r = collect(fs.host())
    s = r.jobs[0].service
    assert s.last_outcome == "failed" and s.error_kind == "safety_abort"
    assert "err_safety_abort" in codes(r, "problem") and r.exit_code == 1
    assert any("Safety abort" in d for i in r.issues for d in i.details)


def test_invalid_grant_in_journal(fs):
    fs.author_setup(result="exit-code")
    fs.journal["rclone-bisync.service"] = (
        'Dec 04 16:28:05 pc rclone[1]: Failed to create file system for "gdrive:": '
        'couldn\'t fetch token: invalid_grant: maybe token expired?\n')
    r = collect(fs.host())
    assert r.jobs[0].service.error_kind == "invalid_grant"
    assert "err_invalid_grant" in codes(r, "problem")
    fix = [i for i in r.issues if i.code == "err_invalid_grant"][0]
    assert fix.fix == "fix_reconnect" and fix.fix_params == {"remote": "gdrive"}


def test_service_never_ran(fs):
    fs.author_setup()
    fs.set_show("rclone-bisync.service", Result="success", ExecMainStatus="0", ActiveState="inactive")
    fs.set_show("rclone-bisync.timer", UnitFileState="enabled", ActiveState="active")
    r = collect(fs.host())
    assert r.jobs[0].service.last_outcome == "never"


def test_systemctl_unavailable_means_unknown(fs):
    fs.author_setup()
    fs.show.clear()
    r = collect(fs.host())
    t = r.jobs[0].timer
    assert t is not None and t.enabled is None and t.active is None
    assert r.jobs[0].service.last_outcome is None


# ------------------------------------------------------------------ other job types

def test_sync_copy_mount_jobs(fs):
    fs.config(DRIVE_OWN_ID + "[db]\ntype = dropbox\nclient_id = y\ntoken = z\n")
    fs.folders("Music", "Backup", "mnt/gdrive")
    fs.user_unit("music.service", "[Service]\nExecStart=rclone sync gdrive:Music %h/Music\n")
    fs.user_unit("backup.service", "[Service]\nExecStart=rclone copy %h/Backup db:Backup\n")
    fs.user_unit("music.timer", "[Timer]\nOnCalendar=hourly\n")
    fs.user_unit("backup.timer", "[Timer]\nOnCalendar=daily\n")
    fs.user_unit("gmount.service",
                 "[Service]\nType=notify\nExecStart=/usr/bin/rclone mount gdrive: %h/mnt/gdrive "
                 "--vfs-cache-mode writes\n")
    fs.process(4242, ["/usr/bin/rclone", "mount", "gdrive:", str(fs.home / "mnt/gdrive"),
                      "--vfs-cache-mode", "writes"])
    r = collect(fs.host())
    by = {j.name: j for j in r.jobs}
    assert by["music.service"].pairs[0].direction == "to_local"
    assert by["music.service"].timer.interval_seconds == 3600
    assert by["backup.service"].pairs[0].direction == "to_remote"
    m = by["gmount.service"].pairs[0]
    assert m.method == "mount" and m.mounted_now is True
    assert "no_timer_warn" not in codes(r)
    assert len(r.jobs) == 3  # the running mount is matched, not duplicated


def test_unknown_mount_process_is_listed(fs):
    fs.config(DRIVE_OWN_ID)
    fs.folders("cloud")
    fs.process(77, ["rclone", "mount", "gdrive:Photos", str(fs.home / "cloud"), "--daemon"])
    fs.process(78, ["/usr/bin/python3", "x.py"])
    r = collect(fs.host())
    [j] = r.jobs
    assert j.source == "process" and j.pairs[0].mounted_now is True


def test_cron_only_setup(fs):
    fs.config(DRIVE_OWN_ID)
    fs.folders("Documents")
    fs.bisync_listings("gdrive:Docs", str(fs.home / "Documents"))
    fs.crontab = "*/30 * * * * /usr/bin/rclone bisync gdrive:Docs $HOME/Documents\n"
    r = collect(fs.host())
    [j] = r.jobs
    assert j.source == "cron" and j.timer.interval_seconds == 1800
    assert j.pairs[0].first_sync_done is True
    assert r.status == "OK"


def test_system_unit_with_rclone(fs):
    fs.config(DRIVE_OWN_ID)
    fs.folders("srv")
    fs.system_unit("rclone-srv.service",
                   f"[Service]\nExecStart=/usr/bin/rclone sync gdrive:srv {fs.home}/srv\n")
    fs.system_unit("nginx.service", "[Service]\nExecStart=/usr/sbin/nginx\n")
    r = collect(fs.host())
    assert [j.name for j in r.jobs] == ["rclone-srv.service"]
    assert r.jobs[0].source == "systemd-system"


def test_template_unit_instances(fs):
    fs.config(DRIVE_OWN_ID)
    fs.folders("mnt/gdrive")
    fs.user_unit("rclone@.service", "[Service]\nExecStart=rclone mount %i: %h/mnt/%i\n")
    wants = fs.home / ".config/systemd/user/default.target.wants"
    wants.mkdir(parents=True)
    (wants / "rclone@gdrive.service").symlink_to("../rclone@.service")
    r = collect(fs.host())
    assert [j.name for j in r.jobs] == ["rclone@gdrive.service"]
    assert r.jobs[0].pairs[0].local_path == str(fs.home / "mnt/gdrive")


def test_masked_unit_ignored(fs):
    fs.config(DRIVE_OWN_ID)
    d = fs.home / ".config/systemd/user"
    d.mkdir(parents=True)
    (d / "old.service").symlink_to("/dev/null")
    r = collect(fs.host())
    assert r.jobs == []


def test_job_uses_unknown_remote(fs):
    fs.config(DRIVE_OWN_ID)
    fs.folders("A")
    fs.user_unit("a.service", "[Service]\nExecStart=rclone sync onedrive:A %h/A\n")
    r = collect(fs.host())
    assert "remote_unknown" in codes(r, "problem")


def test_several_clouds_and_jobs(fs):
    fs.author_setup()
    fs.config(DRIVE_OWN_ID + "[db]\ntype = dropbox\nclient_id = y\ntoken = z\n")
    fs.folders("Dropbox")
    fs.crontab = "@hourly rclone sync db: ~/Dropbox\n"
    r = collect(fs.host())
    assert [x.name for x in r.remotes] == ["gdrive", "db"]
    assert len(r.jobs) == 2 and r.status == "OK"


# ------------------------------------------------------------------ online

def test_online_checks_remote_paths(fs):
    fs.author_setup(folders=["Documents", "Videos"])
    fs.lsd["gdrive:Linux_Kompyuter/Videos"] = (3, "ERROR : error listing: directory not found")
    r = collect(fs.host(allow_network=True), online=True)
    by = {p.remote_path: p for p in r.jobs[0].pairs}
    assert by["Linux_Kompyuter/Documents"].remote_exists is True
    assert by["Linux_Kompyuter/Videos"].remote_exists is False
    assert "remote_path_missing" in codes(r, "problem")


def test_no_network_by_default(fs):
    fs.author_setup()
    collect(fs.host())
    assert not any(c[1:2] == ["lsd"] for c in fs.calls)


# ------------------------------------------------------------------ safety

def test_only_allowlisted_commands_were_run(fs):
    fs.author_setup(result="exit-code")
    fs.crontab = "*/5 * * * * rclone sync gdrive:x ~/x\n"
    collect(fs.host(allow_network=True), online=True)
    for argv in fs.calls:
        check_allowed(argv, allow_network=True)  # raises if not allowed


def _snapshot(root):
    snap = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            p = os.path.join(dirpath, name)
            st = os.lstat(p)
            digest = ""
            if os.path.isfile(p) and not os.path.islink(p):
                with open(p, "rb") as fh:
                    digest = hashlib.sha256(fh.read()).hexdigest()
            snap[p] = (st.st_mode, st.st_size, st.st_mtime_ns, digest)
    return snap


@pytest.mark.parametrize("setup", ["author", "failed", "cron", "encrypted"])
def test_read_only(fs, setup):
    if setup == "author":
        fs.author_setup()
    elif setup == "failed":
        fs.author_setup(result="exit-code", resynced=False)
    elif setup == "cron":
        fs.config(DRIVE_SHARED_KEY)
        fs.crontab = "*/30 * * * * rclone bisync gdrive:Docs ~/Documents\n"
    else:
        fs.author_setup()
        fs.config("RCLONE_ENCRYPT_V0:\nXYZ\n")
    before = _snapshot(fs.root)
    collect(fs.host(allow_network=True), online=True)
    assert _snapshot(fs.root) == before


SECRETS = ["SECRET123", "TOKEN123", "REFRESH123", "1234-abc", "KEY123", "PASS123"]


def test_no_secrets_in_report(fs):
    fs.author_setup(result="exit-code")
    fs.config(DRIVE_OWN_ID
              + "[c]\ntype = crypt\nremote = gdrive:enc\npassword = PASS123\nkey = KEY123\n"
              + "[otf]\ntype = alias\nremote = :s3,secret_access_key=SECRET123:b\n")
    fs.user_unit("x.service", "[Service]\nExecStart=rclone sync gdrive:X %h/X "
                 "--drive-client-secret SECRET123 --drive-token TOKEN123\n")
    fs.journal["rclone-bisync.service"] = (
        'Dec 04 rclone[1]: token={"access_token":"TOKEN123"} invalid_grant\n'
        "Dec 04 rclone[1]: ERROR : Safety abort: too many deletes\n")
    r = collect(fs.host())
    dump = json.dumps(r.to_dict(), ensure_ascii=False) + repr(r)
    for s in SECRETS:
        assert s not in dump, s


def test_every_issue_code_is_translated(fs):
    fs.author_setup(result="exit-code", resynced=False)
    fs.config(DRIVE_SHARED_KEY + "[b]\ntype = box\n")
    fs.user_unit("a.service", "[Service]\nExecStart=rclone sync onedrive:A %h/Nope\n")
    r = collect(fs.host())
    import rclone_report.collect as c
    import inspect, re
    src = inspect.getsource(c)
    used = set(re.findall(r'"((?:err|fix|no|token|timer|first|local|remote|service|rclone|config|consent)_[a-z_]+)"', src))
    missing = sorted(k for k in used if k not in EN)
    assert not missing, missing
    for i in r.issues:
        assert i.code in EN and (i.fix is None or i.fix in EN)


def test_detector_crash_does_not_crash_report(fs, monkeypatch):
    fs.author_setup()
    import rclone_report.collect as c

    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(c, "detect_systemd", boom)
    r = collect(fs.host())
    assert r.jobs == [] and r.remotes  # rest of the report still there


def test_runner_rejects_forbidden_even_if_code_tries(fs):
    with pytest.raises(CommandNotAllowed):
        fs.host().runner.run(["rclone", "config", "show"])


def test_limited_mode_reads_only_named_units(fs):
    fs.author_setup(result="exit-code")
    fs.user_unit("other.service", "[Service]\nExecStart=rclone sync gdrive:X %h/X\n")
    fs.write(".config/systemd/user/rclone-bisync.service.d/x.conf", "[Service]\nExecStart=\n")
    fs.crontab = "*/5 * * * * rclone sync gdrive:y ~/y\n"
    fs.process(5, ["rclone", "mount", "gdrive:", "/m"])
    h = fs.host(check_system_units=False)
    h.only_units = ["rclone-bisync.service", "rclone-bisync.timer"]
    h.check_cron = h.check_processes = h.check_journal = h.read_scripts = False
    r = collect(h)
    assert [j.name for j in r.jobs] == ["rclone-bisync.service"]
    assert len(r.jobs[0].pairs) == 5          # drop-in was NOT read
    assert r.jobs[0].timer.interval_seconds == 900
    progs = {c[0] for c in fs.calls}
    assert "crontab" not in progs and "journalctl" not in progs
    shown = {c[3] for c in fs.calls if c[0] == "systemctl"}
    assert shown == {"rclone-bisync.service", "rclone-bisync.timer"}


def test_monotonic_timer_next_run_is_estimated(fs):
    fs.author_setup()
    fs.set_show("rclone-bisync.timer", UnitFileState="enabled", ActiveState="active",
                NextElapseUSecRealtime="", LastTriggerUSec="Fri 2026-12-04 23:01:12 +05")
    r = collect(fs.host())
    assert r.jobs[0].timer.next_run == "2026-12-04 23:16"
