#!/usr/bin/env python3
"""Render every test scenario (fake machines only) into samples/*.txt.

Usage: python3 scripts/show_samples.py [--ascii]
Nothing on the real machine is read: each scenario is a fake home
created in a temporary folder under build/ and removed afterwards.
"""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from rclone_report.cli import main  # noqa: E402
from conftest import FakeSystem  # noqa: E402
from scenarios import SCENARIOS, FakeOut  # noqa: E402


def render(name, lang, extra):
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        fs = FakeSystem(Path(tmp))
        SCENARIOS[name](fs)
        out, err = FakeOut(), FakeOut()
        code = main(["--lang", lang, *extra], host=fs.host(), stdout=out, stderr=err,
                    environ={"LANG": "en_US.UTF-8", "COLUMNS": "80"})
        return code, out.getvalue()


def main_():
    extra = sys.argv[1:]
    outdir = ROOT / "samples"
    outdir.mkdir(exist_ok=True)
    for lang in ("en", "uz"):
        chunks = []
        for name in SCENARIOS:
            code, text = render(name, lang, extra)
            bar = "=" * 80
            chunks.append(f"{bar}\n# scenario: {name}    (exit code {code})\n{bar}\n{text}")
        (outdir / f"terminal-{lang}.txt").write_text("\n".join(chunks), encoding="utf-8")
    print(f"wrote {outdir}/terminal-en.txt and terminal-uz.txt ({len(SCENARIOS)} scenarios each)")


if __name__ == "__main__":
    main_()
