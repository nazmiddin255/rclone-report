"""User-facing strings in English and Uzbek.

All Uzbek text uses the NEW Uzbek alphabet: ö ğ ş ç (not o' g' sh ch).
Commands, flags, product names and technical terms stay in English.
"""

from __future__ import annotations

from typing import Mapping, Optional

SUPPORTED = ("en", "uz")

RCLONE_DRIVE_DOCS = "https://rclone.org/drive/#making-your-own-client-id"
RCLONE_INSTALL_URL = "https://rclone.org/install/"

EN = {
    # Header / status
    "app_name": "Rclone report",
    "title": "Rclone status",
    "status_label": "Status",
    "status_ok": "All good",
    "status_warn": "Needs attention",
    "status_problem": "Problem",
    "status_not_connected": "Not connected",
    "read_only_note": "Read-only: this tool changes nothing.",
    # Table
    "col_cloud": "CLOUD",
    "col_computer": "COMPUTER",
    "cloud": "Cloud",
    "computer": "Computer",
    "own_client_id": "Own Client ID",
    "own_client_id_short": "own Client ID",
    "shared_client_id_short": "shared rclone key",
    "wraps": "wraps {target}",
    "yes": "yes",
    "no": "no",
    "unknown": "unknown",
    # Methods
    "method": "Method",
    "method_bisync": "bisync (two-way)",
    "method_sync": "sync (one-way)",
    "method_copy": "copy (one-way, no deletes)",
    "method_move": "move (moves files)",
    "method_mount": "mount (cloud as a folder)",
    "mounted_at": "mounted at {path}",
    "mount_running": "mounted now",
    "arrow_two_way": "two-way sync (rclone)",
    "arrow_one_way": "one-way sync (rclone)",
    "cron_job": "cron job",
    # Timer / last run
    "timer": "Timer",
    "timer_enabled_next": "enabled, next {time}",
    "timer_enabled": "enabled",
    "timer_every": "every {interval}",
    "timer_disabled": "disabled",
    "timer_none": "No automatic sync, manual only",
    "interval_min": "{n} min",
    "interval_hour": "{n} h",
    "interval_day": "{n} days",
    "interval_one_day": "1 day",
    "last_run": "Last sync",
    "last_run_success": "success",
    "last_run_failed": "failed",
    "last_run_never": "never",
    # Not connected / rclone missing
    "not_connected_title": "No cloud connected yet",
    "next_steps": "Next steps:",
    "step_install": "Install rclone: sudo apt install rclone",
    "step_client_id": "Create your own Google Client ID and Secret: {url}",
    "step_config": "Connect the cloud: rclone config",
    "rclone_missing": "rclone is not installed",
    "rclone_install_hint": "Install it: sudo apt install rclone  (or {url})",
    "rclone_from": "rclone installed via {kind}",
    "config_missing": "No rclone config file found",
    "config_empty": "The rclone config has no clouds yet",
    "config_encrypted": "The rclone config is encrypted (password-protected), so its clouds cannot be read. Sync jobs are still shown.",
    # Warnings / problems and fixes
    "what_to_do": "What to do",
    "no_client_id": "No own Client ID found. The shared key may be slow.",
    "fix_client_id": "Create your own Client ID and Secret: {url}",
    "why_client_id": "Google cannot give one shared key to everyone, so rclone asks each user to create their own.",
    "consent_hint": "Set the OAuth consent screen to \"In production\", otherwise the token can expire after 7 days (invalid_grant).",
    "token_missing": "Not authorised: no token for {remote}",
    "fix_reconnect": "Run: rclone config reconnect {remote}:",
    "remote_unknown": "The cloud {remote} used by a sync job is not in the rclone config",
    "fix_remote_unknown": "Check the cloud name: rclone listremotes",
    "local_missing": "Local folder is missing: {path}",
    "fix_local_missing": "Create the folder or fix the path in the sync job.",
    "first_sync_missing": "First sync (--resync) not done yet",
    "fix_first_sync": "Run bisync once by hand with --resync.",
    "no_timer_warn": "No timer: files sync only when you run the command yourself.",
    "fix_no_timer": "This is fine if you sync by hand. For automatic sync, add a systemd timer.",
    "timer_disabled_warn": "The timer exists but is disabled.",
    "fix_timer_disabled": "Enable it: systemctl --user enable --now {unit}",
    "service_failed": "Last sync failed",
    "err_safety_abort": "bisync stopped itself to protect your files (too many deletes).",
    "fix_safety_abort": "Check what was deleted, then run bisync once by hand with --resync.",
    "err_invalid_grant": "The token expired or was revoked (invalid_grant).",
    "err_dns": "No internet or DNS problem.",
    "fix_dns": "Check the internet connection; the next run will try again.",
    "err_generic": "The sync job ended with an error.",
    "fix_generic": "See the log: journalctl --user -u {unit} -n 20",
    # Online check
    "online_notice": "--online: will run a read-only check: {command}",
    "remote_path_missing": "Cloud folder not found: {path}",
    # Window / hint
    "hint_terminal": "You can also check in the terminal:",
    "copy": "Copy",
    "copied": "Copied",
    "close": "Close",
    "gui_missing": "The window needs python3-gi (GTK 3). Install: sudo apt install python3-gi gir1.2-gtk-3.0. Showing the terminal report instead.",
    "linux_only": "Linux only.",
    "gui_no_display": "No graphical display found. Showing the terminal report instead.",
    "no_jobs_for_remote": "no sync job uses it",
    "jobs_title": "SYNC JOBS",
    "notes_title": "WARNINGS",
    "src_systemd-user": "systemd, user",
    "src_systemd-system": "systemd, system",
    "src_cron": "cron",
    "src_process": "running process",
    "mount_not_running": "not mounted now",
    "cron_schedule": "cron: {schedule}",
    "config_label": "Config",
}

UZ = {
    # Header / status
    "app_name": "Rclone report",
    "title": "Rclone holati",
    "status_label": "Holat",
    "status_ok": "Hammasi joyida",
    "status_warn": "E'tibor beriş kerak",
    "status_problem": "Muammo bor",
    "status_not_connected": "Ulanmagan",
    "read_only_note": "Faqat öqiydi: bu dastur heç narsani özgartirmaydi.",
    # Table
    "col_cloud": "BULUTDA",
    "col_computer": "KOMPYUTERDA",
    "cloud": "Bulut",
    "computer": "Kompyuter",
    "own_client_id": "Şaxsiy Client ID",
    "own_client_id_short": "şaxsiy Client ID",
    "shared_client_id_short": "umumiy rclone kaliti",
    "wraps": "asosi: {target}",
    "yes": "ha",
    "no": "yöq",
    "unknown": "noma'lum",
    # Methods
    "method": "Usul",
    "method_bisync": "bisync (ikki tomonlama)",
    "method_sync": "sync (bir tomonlama)",
    "method_copy": "copy (bir tomonlama, öçirmaydi)",
    "method_move": "move (fayllarni köçiradi)",
    "method_mount": "mount (bulut papka sifatida)",
    "mounted_at": "ulangan joyi: {path}",
    "mount_running": "hozir ulangan",
    "arrow_two_way": "ikki tomonlama sinxron (rclone)",
    "arrow_one_way": "bir tomonlama sinxron (rclone)",
    "cron_job": "cron vazifasi",
    # Timer / last run
    "timer": "Timer",
    "timer_enabled_next": "yoqilgan, keyingisi {time}",
    "timer_enabled": "yoqilgan",
    "timer_every": "har {interval}",
    "timer_disabled": "öçirilgan",
    "timer_none": "Avtomatik sinxron yöq, faqat qölda",
    "interval_min": "{n} daqiqa",
    "interval_hour": "{n} soat",
    "interval_day": "{n} kun",
    "interval_one_day": "1 kun",
    "last_run": "Oxirgi sinxronlaş",
    "last_run_success": "muvaffaqiyatli",
    "last_run_failed": "muvaffaqiyatsiz",
    "last_run_never": "hali bölmagan",
    # Not connected / rclone missing
    "not_connected_title": "Hali bulut ulanmagan",
    "next_steps": "Keyingi qadamlar:",
    "step_install": "rclone örnating: sudo apt install rclone",
    "step_client_id": "Google uçun şaxsiy Client ID va Secret yarating: {url}",
    "step_config": "Bulutni ulang: rclone config",
    "rclone_missing": "rclone örnatilmagan",
    "rclone_install_hint": "Örnatiş: sudo apt install rclone  (yoki {url})",
    "rclone_from": "rclone {kind} orqali örnatilgan",
    "config_missing": "rclone sozlama fayli topilmadi",
    "config_empty": "rclone sozlamasida hali bulut yöq",
    "config_encrypted": "rclone sozlamasi şifrlangan (parol bilan himoyalangan), şuning uçun bulutlar röyxatini öqib bölmaydi. Sinxron vazifalari baribir körsatiladi.",
    # Warnings / problems and fixes
    "what_to_do": "Nima qiliş kerak",
    "no_client_id": "Şaxsiy Client ID topilmadi. Umumiy kalit sekin bölişi mumkin.",
    "fix_client_id": "Özingizning Client ID va Secret kalitingizni yarating: {url}",
    "why_client_id": "Google hammaga bitta umumiy kalit bera olmaydi, şuning uçun rclone har bir foydalanuvçidan özining kalitini yaratişni söraydi.",
    "consent_hint": "OAuth consent screen \"In production\" holatida bölsin, aks holda token 7 kundan keyin eskiradi (invalid_grant).",
    "token_missing": "{remote} uçun ruxsat berilmagan (token yöq)",
    "fix_reconnect": "Buyruqni işga tuşiring: rclone config reconnect {remote}:",
    "remote_unknown": "Sinxron vazifasidagi {remote} bulut rclone sozlamasida yöq",
    "fix_remote_unknown": "Bulut nomini tekşiring: rclone listremotes",
    "local_missing": "Kompyuterdagi papka yöq: {path}",
    "fix_local_missing": "Papkani yarating yoki sinxron vazifasidagi yölni tuzating.",
    "first_sync_missing": "Birinçi sinxronlaş (--resync) hali qilinmagan",
    "fix_first_sync": "bisync buyruğini bir marta qölda --resync bilan işga tuşiring.",
    "no_timer_warn": "Timer yöq: fayllar faqat siz buyruqni özingiz işga tuşirganingizda sinxronlanadi.",
    "fix_no_timer": "Qölda sinxronlasangiz, bu normal holat. Avtomatik sinxron uçun systemd timer qöşing.",
    "timer_disabled_warn": "Timer bor, lekin öçirilgan.",
    "fix_timer_disabled": "Yoqiş: systemctl --user enable --now {unit}",
    "service_failed": "Oxirgi sinxronlaş muvaffaqiyatsiz tugadi",
    "err_safety_abort": "bisync fayllaringizni himoya qiliş uçun özini töxtatdi (juda köp öçiriş).",
    "fix_safety_abort": "Nima öçirilganini tekşiring, keyin bisync buyruğini bir marta qölda --resync bilan işga tuşiring.",
    "err_invalid_grant": "Token eskirgan yoki bekor qilingan (invalid_grant).",
    "err_dns": "Internet yöq yoki DNS muammosi.",
    "fix_dns": "Internet ulanişini tekşiring; keyingi safar yana urinib köradi.",
    "err_generic": "Sinxron vazifasi xato bilan tugadi.",
    "fix_generic": "Jurnalni köring: journalctl --user -u {unit} -n 20",
    # Online check
    "online_notice": "--online: faqat öqiydigan tekşiruv bajariladi: {command}",
    "remote_path_missing": "Bulutdagi papka topilmadi: {path}",
    # Window / hint
    "hint_terminal": "Terminalga kirib tekşirişingiz mumkin:",
    "copy": "Nusxalaş",
    "copied": "Nusxalandi",
    "close": "Yopiş",
    "gui_missing": "Oyna uçun python3-gi (GTK 3) kerak. Örnatiş: sudo apt install python3-gi gir1.2-gtk-3.0. Hozir terminal hisoboti körsatiladi.",
    "linux_only": "Faqat Linux uçun.",
    "gui_no_display": "Grafik ekran topilmadi. Hozir terminal hisoboti körsatiladi.",
    "no_jobs_for_remote": "heç bir sinxron vazifa işlatmaydi",
    "jobs_title": "SINXRON VAZIFALARI",
    "notes_title": "OGOHLANTIRIŞLAR",
    "src_systemd-user": "systemd, foydalanuvçi",
    "src_systemd-system": "systemd, tizim",
    "src_cron": "cron",
    "src_process": "işlab turgan jarayon",
    "mount_not_running": "hozir ulanmagan",
    "cron_schedule": "cron: {schedule}",
    "config_label": "Sozlama",
}

STRINGS = {"en": EN, "uz": UZ}


def lang_from_locale(environ: Mapping[str, str]) -> str:
    """Pick a language from the usual locale variables (uz* -> Uzbek)."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        value = environ.get(var, "")
        if value:
            return "uz" if value.lower().startswith("uz") else "en"
    return "en"


def resolve_language(
    cli_lang: Optional[str],
    environ: Mapping[str, str],
    utf8_ok: bool = True,
) -> str:
    """--lang > RCLONE_REPORT_LANG > locale. Non-UTF-8 terminals get English."""
    if not utf8_ok:
        return "en"
    for candidate in (cli_lang, environ.get("RCLONE_REPORT_LANG")):
        if candidate:
            c = candidate.strip().lower()
            if c in SUPPORTED:
                return c
    return lang_from_locale(environ)


def t(key: str, lang: str = "en", **kwargs: object) -> str:
    """Translate `key`; falls back to English, then to the key itself."""
    table = STRINGS.get(lang, EN)
    text = table.get(key) or EN.get(key) or key
    return text.format(**kwargs) if kwargs else text
