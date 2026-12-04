"""Window view-model tests (no GTK needed)."""

import pytest

from rclone_report.collect import collect
from rclone_report.gui_model import build_model
from rclone_report.render_terminal import Style, render

from scenarios import SCENARIOS
from test_collect import SECRETS


@pytest.mark.parametrize("name", sorted(SCENARIOS))
@pytest.mark.parametrize("lang", ["en", "uz"])
def test_model_builds_for_every_scenario_without_secrets(fs, name, lang):
    SCENARIOS[name](fs)
    m = build_model(collect(fs.host()), lang, home=str(fs.home))
    text = m.all_text()
    assert m.window_title == "Rclone report"
    for s in SECRETS:
        assert s not in text


def test_connected_state(fs):
    SCENARIOS["all_good_5_pairs"](fs)
    m = build_model(collect(fs.host()), "uz", home=str(fs.home))
    assert m.state == "ok" and m.pill == "Hammasi joyida"
    assert m.title == "Rclone holati / Rclone status"
    assert m.cloud_name == "gdrive" and m.computer_label == "ali@pc"
    assert m.two_way and m.arrow_label == "ikki tomonlama sinxron (rclone)"
    assert len(m.rows) == 5 and all(r.mark == "✔" for r in m.rows)
    assert m.timer_value == "yoqilgan, keyingisi 16:43, har 15 daqiqa" or "16:43" in m.timer_value
    assert m.last_value == "muvaffaqiyatli" and m.last_state == "ok"
    assert m.banners == [] and m.steps == []
    assert m.hint == "Terminalga kirib tekşirişingiz mumkin:"
    assert (m.copy_label, m.close_label, m.command) == ("Nusxalaş", "Yopiş", "rclone-report")


def test_partial_state(fs):
    SCENARIOS["timer_missing"](fs)
    m = build_model(collect(fs.host()), "uz", home=str(fs.home))
    assert m.state == "warn"
    assert m.timer_value == "Avtomatik sinxron yöq, faqat qölda"
    assert any(b.state == "warn" for b in m.banners)


def test_problem_state(fs):
    SCENARIOS["safety_abort"](fs)
    m = build_model(collect(fs.host()), "en", home=str(fs.home))
    assert m.state == "problem" and m.last_state == "problem"
    assert any("Safety abort" in d for b in m.banners for d in b.details)


def test_not_connected_state(fs):
    m = build_model(collect(fs.host()), "uz", home=str(fs.home))
    assert m.state == "grey" and m.rows == []
    assert m.steps_title == "Hali bulut ulanmagan" and len(m.steps) == 3


def test_gui_and_terminal_show_the_same_data(fs):
    SCENARIOS["local_folder_missing"](fs)
    r = collect(fs.host())
    m = build_model(r, "en", home=str(fs.home))
    term = render(r, Style(lang="en", home=str(fs.home)))
    for row in m.rows:
        assert row.local in term
    flat = " ".join(term.split())
    for b in m.banners:
        assert " ".join(b.text.split()) in flat
