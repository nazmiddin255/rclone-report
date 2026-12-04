import json
import re

import pytest

from rclone_report.cli import main
from rclone_report.i18n import EN, UZ

from scenarios import SCENARIOS, FakeOut
from test_collect import SECRETS

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def run(fs, *args, encoding="utf-8", tty=False, env=None):
    out, err = FakeOut(encoding, tty), FakeOut(encoding, tty)
    environ = {"LANG": "en_US.UTF-8", "COLUMNS": "80"}
    environ.update(env or {})
    code = main(list(args), host=fs.host(), stdout=out, stderr=err, environ=environ)
    return code, out.getvalue(), err.getvalue()


@pytest.mark.parametrize("name", sorted(SCENARIOS))
@pytest.mark.parametrize("lang", ["en", "uz"])
def test_every_scenario_renders_without_secrets(fs, name, lang):
    SCENARIOS[name](fs)
    code, out, err = run(fs, "--lang", lang)
    assert out.strip() and code in (0, 1, 2)
    code_j, out_j, _ = run(fs, "--json")
    assert code_j == code
    json.loads(out_j)
    for s in SECRETS:
        assert s not in out + err + out_j


def test_all_good_output(fs):
    SCENARIOS["all_good_5_pairs"](fs)
    code, out, _ = run(fs)
    assert code == 0
    assert "Status: OK" in out
    assert "gdrive (Google Drive, own Client ID)" in out
    assert out.count("⇄") == 5 and out.count("✔") == 5
    assert "~/Desktop/Kerakli_buyruqlar" in out
    assert "bisync (two-way)" in out
    assert "every 15 min" in out
    assert "WARNINGS" not in out


def test_uzbek_output(fs):
    SCENARIOS["timer_missing"](fs)
    code, out, _ = run(fs, "--lang", "uz")
    assert code == 0
    assert "BULUTDA" in out and "KOMPYUTERDA" in out
    assert "Avtomatik sinxron yöq, faqat qölda" in out
    assert "Holat: WARN" in out


def test_env_language(fs):
    SCENARIOS["all_good_5_pairs"](fs)
    _, out, _ = run(fs, env={"RCLONE_REPORT_LANG": "uz"})
    assert "Hammasi joyida" in out


def test_ascii_mode(fs):
    SCENARIOS["first_resync_missing"](fs)
    _, out, _ = run(fs, "--ascii")
    assert "<==>" in out and " !" in out
    assert not re.search(r"[^\x00-\x7f]", out)


def test_non_utf8_terminal_falls_back_to_ascii_english(fs):
    SCENARIOS["all_good_5_pairs"](fs)
    _, out, _ = run(fs, "--lang", "uz", encoding="ascii")
    assert not re.search(r"[^\x00-\x7f]", out)
    assert "Status: OK" in out


def test_color_only_on_tty(fs):
    SCENARIOS["all_good_5_pairs"](fs)
    _, out, _ = run(fs)
    assert not ANSI.search(out)
    _, out, _ = run(fs, tty=True)
    assert ANSI.search(out)
    _, out, _ = run(fs, tty=True, env={"NO_COLOR": "1"})
    assert not ANSI.search(out)
    _, out, _ = run(fs, "--no-color", tty=True)
    assert not ANSI.search(out)


@pytest.mark.parametrize("cols", ["40", "60", "72"])
@pytest.mark.parametrize("name", ["all_good_5_pairs", "long_paths", "safety_abort", "sync_copy_mount"])
def test_narrow_terminal(fs, cols, name):
    SCENARIOS[name](fs)
    _, out, _ = run(fs, env={"COLUMNS": cols})
    width = max(60, int(cols))
    for line in out.splitlines():
        # long URLs/commands may stay whole; everything else must fit
        if "http" in line or "journalctl" in line or "systemctl" in line:
            continue
        assert len(line) <= width, line


def test_long_path_is_shortened_on_folder_boundary(fs):
    SCENARIOS["long_paths"](fs)
    _, out, _ = run(fs, env={"COLUMNS": "60"})
    row = [ln for ln in out.splitlines() if "⇄" in ln][0]
    assert "…/" in row and "Contracts_and_Invoices" in row


def test_exit_codes(fs):
    SCENARIOS["safety_abort"](fs)
    code, out, _ = run(fs)
    assert code == 1 and "Safety abort" in out and "PROBLEM" in out


def test_not_connected_shows_three_steps(fs):
    code, out, _ = run(fs, "--lang", "uz")
    assert code == 2
    assert "Hali bulut ulanmagan" in out
    assert "1. " in out and "2. " in out and "3. " in out and "rclone config" in out
    assert "BULUTDA" not in out


def test_rclone_missing_message(fs):
    fs.remove_rclone()
    code, out, _ = run(fs)
    assert code == 2 and "rclone is not installed" in out and "sudo apt install rclone" in out


def test_json_shape(fs):
    SCENARIOS["all_good_5_pairs"](fs)
    code, out, _ = run(fs, "--json")
    d = json.loads(out)
    assert d["status"] == "OK" and d["exit_code"] == code == 0
    assert len(d["jobs"][0]["pairs"]) == 5
    assert d["remotes"][0] == {"name": "gdrive", "type": "drive", "type_name": "Google Drive",
                               "own_client_id": True, "authorised": True, "wraps": []}


def test_online_announces_before_running(fs):
    SCENARIOS["one_pair"](fs)
    code, out, err = run(fs, "--online")
    assert "rclone lsd gdrive:Linux_Kompyuter/Documents --max-depth 0" in err
    assert any(c[1:2] == ["lsd"] for c in fs.calls)


def test_gui_without_gi_falls_back(fs, monkeypatch):
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name in ("gi",) or name.endswith("render_gui") or (a and a[2] and "render_gui" in a[2]):
            raise ImportError("no gi")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    SCENARIOS["all_good_5_pairs"](fs)
    code, out, err = run(fs, "--gui")
    assert "python3-gi" in err and "Status: OK" in out


def test_all_render_keys_exist():
    import inspect
    import rclone_report.render_terminal as rt
    used = set(re.findall(r'tr\("([a-z_]+)"', inspect.getsource(rt)))
    assert used and used <= set(EN) and used <= set(UZ)


def test_gui_without_display_falls_back(fs, monkeypatch):
    import sys
    import types
    fake = types.ModuleType("rclone_report.render_gui")
    fake.display_available = lambda: False
    fake.run = lambda *a: (_ for _ in ()).throw(AssertionError("must not open a window"))
    monkeypatch.setitem(sys.modules, "rclone_report.render_gui", fake)
    import rclone_report
    monkeypatch.setattr(rclone_report, "render_gui", fake, raising=False)
    SCENARIOS["all_good_5_pairs"](fs)
    code, out, err = run(fs, "--gui", "--lang", "uz")
    assert "Grafik ekran topilmadi" in err and "Holat: OK" in out and code == 0
