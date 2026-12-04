import re
import string

import pytest

from rclone_report.i18n import EN, UZ, resolve_language, t

# English loanwords / technical terms that may legitimately contain sh/ch etc.
ALLOWED_WORDS = {
    "rclone", "bisync", "timer", "google", "chrome", "client", "secret", "token",
    "oauth", "systemd", "systemctl", "journalctl", "crontab", "cron", "flatpak",
    "snap", "sudo", "apt", "install", "config", "reconnect", "resync", "push",
    "python3-gi", "gir1.2-gtk-3.0", "gtk", "linux", "dns", "invalid_grant",
}

OLD_FORMS = re.compile(r"[oOgG]['‘’ʻʼ`]|sh|ch", re.IGNORECASE)


def _uz_words(text):
    text = re.sub(r"\{[^}]*\}", " ", text)          # placeholders
    text = re.sub(r"https?://\S+", " ", text)       # URLs
    for word in re.findall(r"[\w'‘’ʻʼ`.\-]+", text):
        yield word


def test_same_keys():
    assert set(EN) == set(UZ)


def test_same_placeholders():
    fmt = string.Formatter()
    for key in EN:
        en = {f for _, f, _, _ in fmt.parse(EN[key]) if f}
        uz = {f for _, f, _, _ in fmt.parse(UZ[key]) if f}
        assert en == uz, key


@pytest.mark.parametrize("key", sorted(UZ))
def test_uzbek_uses_new_alphabet(key):
    bad = [
        w for w in _uz_words(UZ[key])
        if w.lower().strip(".-") not in ALLOWED_WORDS
        and not w.startswith("-")
        and OLD_FORMS.search(w)
    ]
    assert not bad, f"{key}: old alphabet in {bad}"


def test_key_uzbek_strings_exact():
    assert UZ["title"] == "Rclone holati"
    assert UZ["status_ok"] == "Hammasi joyida"
    assert UZ["hint_terminal"] == "Terminalga kirib tekşirişingiz mumkin:"
    assert UZ["copy"] == "Nusxalaş"
    assert UZ["close"] == "Yopiş"
    assert UZ["no_client_id"] == "Şaxsiy Client ID topilmadi. Umumiy kalit sekin bölişi mumkin."
    assert UZ["not_connected_title"] == "Hali bulut ulanmagan"
    assert UZ["timer_none"] == "Avtomatik sinxron yöq, faqat qölda"
    assert UZ["last_run"] + ": " + UZ["last_run_success"] == "Oxirgi sinxronlaş: muvaffaqiyatli"
    assert "Timer: " + t("timer_enabled_next", "uz", time="16:43") == "Timer: yoqilgan, keyingisi 16:43"


def test_alphabet_checker_catches_old_forms():
    for old in ("o'rnatish", "bo'lsa", "g'ildirak", "ishlaydi", "chizma", "kech"):
        assert OLD_FORMS.search(old)


@pytest.mark.parametrize(
    "cli,env,utf8,expected",
    [
        ("uz", {"LANG": "en_US.UTF-8"}, True, "uz"),
        (None, {"RCLONE_REPORT_LANG": "uz", "LANG": "en_US.UTF-8"}, True, "uz"),
        ("en", {"RCLONE_REPORT_LANG": "uz"}, True, "en"),
        (None, {"LANG": "uz_UZ.UTF-8"}, True, "uz"),
        (None, {"LC_ALL": "C", "LANG": "uz_UZ.UTF-8"}, True, "en"),
        (None, {}, True, "en"),
        ("uz", {"LANG": "uz_UZ.UTF-8"}, False, "en"),  # non-UTF-8 terminal
        ("xx", {"LANG": "uz_UZ.UTF-8"}, True, "uz"),
    ],
)
def test_resolve_language(cli, env, utf8, expected):
    assert resolve_language(cli, env, utf8) == expected


def test_t_fallbacks():
    assert t("copy", "uz") == "Nusxalaş"
    assert t("copy", "fr") == "Copy"
    assert t("no_such_key", "uz") == "no_such_key"


# ---------------------------------------------------------------- docs

from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DOC_ALLOWED = ALLOWED_WORDS | {
    "shields", "github", "issues", "debian", "readme", "changelog", "show",
    "dump", "push", "fetch", "safety", "production", "testing", "consent",
    "screen", "cache", "desktop", "documents", "pictures", "kerakli_hujjatlar",
    "kerakli_buyruqlar", "rclone-report", "tech", "shell",
}


def _strip_markup(text):
    text = re.sub(r"```.*?```", " ", text, flags=re.S)       # code blocks
    text = re.sub(r"`[^`]*`", " ", text)                       # inline code
    text = re.sub(r"<[^>]+>", " ", text)                       # html tags
    text = re.sub(r"\]\([^)]*\)", "] ", text)                  # link targets
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"^\.\S+", " ", text, flags=re.M)            # troff macros
    text = text.replace("\\-", "-")
    return text


def _old_alphabet_words(text):
    bad = []
    for w in _uz_words(_strip_markup(text)):
        lw = w.lower().strip(".-'")
        if lw in DOC_ALLOWED or w.startswith("-") or "/" in w or "_" in w:
            continue
        if OLD_FORMS.search(w):
            bad.append(w)
    return bad


def _between(text, start, end):
    return text.split(start, 1)[1].split(end, 1)[0]


@pytest.mark.parametrize("name,extract", [
    ("README.md", lambda t: _between(t, "<!-- uz:start -->", "<!-- uz:end -->")),
    ("CHANGELOG.md", lambda t: t.split("### Özbekça", 1)[1]),
    ("packaging/rclone-report.desktop",
     lambda t: [ln for ln in t.splitlines() if ln.startswith("Comment[uz]=")][0].split("=", 1)[1]),
    ("packaging/rclone-report.1.in", lambda t: _between(t, ".SH ÖZBEKÇA", ".SH SEE ALSO")),
    ("packaging/copyright.in", lambda t: "Claude Code yordamida yaratilgan."),
])
def test_uzbek_docs_use_new_alphabet(name, extract):
    text = extract((ROOT / name).read_text(encoding="utf-8"))
    assert text.strip()
    bad = _old_alphabet_words(text)
    assert not bad, f"{name}: old alphabet in {bad}"


def test_readme_has_required_parts():
    t = (ROOT / "README.md").read_text(encoding="utf-8")
    uz = _between(t, "<!-- uz:start -->", "<!-- uz:end -->")
    en = t.split("<!-- uz:end -->", 1)[1]
    assert t.index("<!-- uz:start -->") < t.index('<a name="en">')   # Uzbek first
    assert "Muallif%20tek%C5%9Firgan" in uz and "Reviewed%20by%20the%20author" in en
    assert "## Bu loyiha qanday yaratilgan" in uz and "## How this was made" in en
    assert "Claude Code" in uz and "Claude Code" in en
    assert "sudo apt install ./rclone-report_1.0.0_all.deb" in uz and en.count(".deb") >= 2
    for img in re.findall(r'src="(assets/[^"]+)"', t):
        assert (ROOT / img).is_file(), img


def test_checker_catches_old_alphabet_in_docs():
    assert _old_alphabet_words("Bu dastur ishlaydi va o'zgartirmaydi") == ["ishlaydi", "o'zgartirmaydi"]
    assert _old_alphabet_words("`rclone sync` https://x.org/chrome") == []
