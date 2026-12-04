"""Named fake setups shared by tests and scripts/show_samples.py."""

import io

from conftest import DRIVE_OWN_ID, DRIVE_SHARED_KEY, FakeSystem  # noqa: F401


class FakeOut(io.StringIO):
    def __init__(self, encoding="utf-8", tty=False):
        super().__init__()
        self._enc = encoding
        self._tty = tty

    @property
    def encoding(self):
        return self._enc

    def isatty(self):
        return self._tty


def s_rclone_missing(fs):
    fs.remove_rclone()


def s_no_config(fs):
    pass


def s_empty_config(fs):
    fs.config("")


def s_encrypted_config(fs):
    fs.author_setup()
    fs.config("# Encrypted rclone configuration File\n\nRCLONE_ENCRYPT_V0:\nXYZ\n")


def s_all_good_5_pairs(fs):
    fs.author_setup()


def s_one_pair(fs):
    fs.author_setup(folders=["Documents"])


def s_shared_client_id(fs):
    fs.author_setup()
    fs.config(DRIVE_SHARED_KEY)


def s_token_missing(fs):
    fs.author_setup()
    fs.config("[gdrive]\ntype = drive\nclient_id = x\nclient_secret = SECRET123\n")


def s_crypt_alias(fs):
    fs.author_setup(folders=["Documents"])
    fs.config(DRIVE_OWN_ID + "[safe]\ntype = crypt\nremote = gdrive:enc\npassword = PASS123\n"
              "[docs]\ntype = alias\nremote = gdrive:Linux_Kompyuter/Documents\n")


def s_timer_missing(fs):
    fs.author_setup(timer=False)


def s_timer_disabled(fs):
    fs.author_setup(timer_enabled=False)


def s_first_resync_missing(fs):
    fs.author_setup(resynced=False)


def s_local_folder_missing(fs):
    fs.author_setup()
    (fs.home / "Videos").rmdir()


def s_safety_abort(fs):
    fs.author_setup(result="exit-code")
    fs.journal["rclone-bisync.service"] = (
        "Dec 04 16:28:00 pc systemd[900]: Starting rclone bisync...\n"
        "Dec 04 16:28:05 pc rclone[1234]: ERROR : Safety abort: too many deletes (>50%, 120 of 200)\n"
        "Dec 04 16:28:05 pc systemd[900]: rclone-bisync.service: Failed with result 'exit-code'.\n")


def s_invalid_grant(fs):
    fs.author_setup(result="exit-code")
    fs.journal["rclone-bisync.service"] = (
        'Dec 04 16:28:05 pc rclone[1]: Failed to create file system for "gdrive:": '
        "couldn't fetch token: invalid_grant: maybe token expired?\n")


def s_sync_copy_mount(fs):
    fs.config(DRIVE_OWN_ID + "[db]\ntype = dropbox\nclient_id = y\ntoken = z\n")
    fs.folders("Music", "Backup", "mnt/gdrive")
    fs.user_unit("music.service", "[Service]\nExecStart=rclone sync gdrive:Music %h/Music\n")
    fs.user_unit("music.timer", "[Timer]\nOnCalendar=hourly\n")
    fs.set_show("music.timer", UnitFileState="enabled", ActiveState="active",
                NextElapseUSecRealtime="Fri 2026-12-04 17:00:00 +05")
    fs.set_show("music.service", Result="success", ExecMainStatus="0",
                ExecMainStartTimestamp="Fri 2026-12-04 16:00:00 +05")
    fs.user_unit("backup.service", "[Service]\nExecStart=rclone copy %h/Backup db:Backup\n")
    fs.user_unit("backup.timer", "[Timer]\nOnCalendar=daily\n")
    fs.set_show("backup.timer", UnitFileState="enabled", ActiveState="active",
                NextElapseUSecRealtime="Sat 2026-12-05 00:00:00 +05")
    fs.set_show("backup.service", Result="success", ExecMainStatus="0",
                ExecMainStartTimestamp="Fri 2026-12-04 00:00:00 +05")
    fs.user_unit("gmount.service",
                 "[Service]\nExecStart=/usr/bin/rclone mount gdrive: %h/mnt/gdrive --vfs-cache-mode writes\n")
    fs.process(4242, ["/usr/bin/rclone", "mount", "gdrive:", str(fs.home / "mnt/gdrive")])


def s_cron_only(fs):
    fs.config(DRIVE_OWN_ID)
    fs.folders("Documents")
    fs.bisync_listings("gdrive:Docs", str(fs.home / "Documents"))
    fs.crontab = "*/30 * * * * /usr/bin/rclone bisync gdrive:Docs $HOME/Documents\n"


def s_long_paths(fs):
    fs.config(DRIVE_OWN_ID)
    deep = "Projects/Clients/2026/Very_Long_Client_Name_Here/Contracts_and_Invoices"
    fs.folders(deep)
    fs.bisync_listings(f"gdrive:Work/{deep}", str(fs.home / deep))
    fs.user_unit("w.service", f'[Service]\nExecStart=rclone bisync "gdrive:Work/{deep}" "%h/{deep}"\n')
    fs.user_unit("w.timer", "[Timer]\nOnUnitActiveSec=1h\n")
    fs.set_show("w.timer", UnitFileState="enabled", ActiveState="active",
                NextElapseUSecRealtime="Fri 2026-12-04 17:00:00 +05")
    fs.set_show("w.service", Result="success", ExecMainStatus="0",
                ExecMainStartTimestamp="Fri 2026-12-04 16:00:00 +05")


SCENARIOS = {
    name[2:]: fn for name, fn in sorted(globals().items())
    if name.startswith("s_") and callable(fn)
}
