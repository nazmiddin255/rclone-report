"""Command line entry point: rclone-report [options]."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from typing import List, Mapping, Optional, TextIO

from . import __version__
from .collect import Host, Report, collect
from .i18n import resolve_language, t
from .render_terminal import MIN_WIDTH, Style, render


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="rclone-report",
        description="Read-only overview of how rclone is connected on this Linux computer.",
        epilog="Exit codes: 0 = OK/WARN, 1 = PROBLEM, 2 = not connected / rclone missing.",
    )
    p.add_argument("--gui", action="store_true", help="open the report in a small window (GTK 3)")
    p.add_argument("--no-color", action="store_true", help="plain text, no colours")
    p.add_argument("--ascii", action="store_true", help="ASCII only (no box/arrow symbols)")
    p.add_argument("--json", action="store_true", help="print the data as JSON (no secrets)")
    p.add_argument("--online", action="store_true",
                   help="also check that cloud folders exist (read-only: rclone lsd)")
    p.add_argument("--lang", choices=["uz", "en"], help="language (default: from locale)")
    p.add_argument("--version", action="version", version=f"rclone-report {__version__}")
    return p


def stream_is_utf8(stream: TextIO) -> bool:
    enc = (getattr(stream, "encoding", None) or "").lower().replace("-", "")
    return enc in ("utf8", "utf8sig")


def use_color(args: argparse.Namespace, stream: TextIO, environ: Mapping[str, str]) -> bool:
    if args.no_color or "NO_COLOR" in environ or environ.get("TERM") == "dumb":
        return False
    isatty = getattr(stream, "isatty", None)
    return bool(isatty and isatty())


def terminal_width(environ: Mapping[str, str]) -> int:
    cols = environ.get("COLUMNS", "")
    if cols.isdigit():
        return int(cols)
    return shutil.get_terminal_size((80, 24)).columns


def main(argv: Optional[List[str]] = None, host: Optional[Host] = None,
         stdout: Optional[TextIO] = None, stderr: Optional[TextIO] = None,
         environ: Optional[Mapping[str, str]] = None) -> int:
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    env = os.environ if environ is None else environ
    args = build_parser().parse_args(argv)

    utf8 = stream_is_utf8(out)
    lang = resolve_language(args.lang, env, utf8_ok=utf8)
    ascii_only = args.ascii or not utf8

    if host is None:
        host = Host.real(allow_network=args.online)
    else:
        host.runner.allow_network = args.online

    def announce(commands: List[List[str]]) -> None:
        for argv_ in commands:
            print(t("online_notice", lang, command=" ".join(argv_)), file=err)
        err.flush()

    report: Report = collect(host, online=args.online, on_online=announce)

    if args.json:
        json.dump(report.to_dict(), out, ensure_ascii=not utf8, indent=2)
        out.write("\n")
        return report.exit_code

    if args.gui:
        try:
            from . import render_gui  # needs python3-gi
        except ImportError:
            print(t("gui_missing", lang), file=err)
        else:
            if render_gui.display_available():
                try:
                    return render_gui.run(report, lang)
                except RuntimeError:
                    pass
            print(t("gui_no_display", lang), file=err)

    style = Style(
        lang=lang,
        color=use_color(args, out, env),
        ascii=ascii_only,
        width=max(MIN_WIDTH, terminal_width(env)),
        home=str(host.home),
    )
    out.write(render(report, style))
    return report.exit_code


def entry() -> None:
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except BrokenPipeError:
        sys.exit(0)


if __name__ == "__main__":
    entry()
