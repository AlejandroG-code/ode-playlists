"""CLI entry point for Lilt for Linux."""

from __future__ import annotations

import os
import signal
import sys

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from .config import shared_settings
from .icon_gen import save_icon_png
from .selftest import render_preview, run_selftest
from .styles import LyricStyle


def _print_help() -> None:
    print(
        "Ode — word-by-word animated lyrics player\n"
        "\n"
        "Usage:\n"
        "  python3 -m lilt [options]\n"
        "\n"
        "Options:\n"
        "  --selftest                           Run parser, palette, icon & geometry self-tests\n"
        "  --preview OUT [TIME] [W] [H] [STYLE] Render a single PNG frame (headless-safe)\n"
        "  --generate-icon OUT [SIZE]           Generate the Ode PNG icon\n"
        "  --style NAME                         Start with a specific style\n"
        "  --fullscreen                         Start in fullscreen mode\n"
        "  --overlay                            Start in always-on-top mode\n"
        "  --island                             Start directly in Floating Island mode\n"
        "  --playlists                          Open Spotify Playlist Studio on launch\n"
        "  --sync-preset NAME [--profile P] [--dry-run]\n"
        "                                       Run a saved Spotify Smart Preset headless\n"
        "  --demo                               Start with built-in sample lyrics\n"
        "  --no-tray                            Disable system tray icon\n"
        "  -h, --help                           Show this help\n"
    )


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if "-h" in args or "--help" in args:
        _print_help()
        return 0

    if "--selftest" in args:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        _app = QGuiApplication([sys.argv[0]])
        run_selftest()
        return 0

    if "--sync-preset" in args:
        idx = args.index("--sync-preset")
        if idx + 1 >= len(args):
            print("error: --sync-preset requires a preset name", file=sys.stderr)
            return 2
        preset_name = args[idx + 1]
        profile = "default"
        if "--profile" in args:
            p_idx = args.index("--profile")
            if p_idx + 1 < len(args):
                profile = args[p_idx + 1]
        dry_run = "--dry-run" in args
        from .spotify import run_preset_headless

        try:
            report = run_preset_headless(
                preset_name,
                profile=profile,
                dry_run=dry_run,
                on_progress=lambda msg: print(f"[ode] {msg}"),
            )
            print(
                f"[ode] OK: {report.playlist_name} | "
                f"+{report.added_count} añadidos, {report.skipped_count} omitidos, "
                f"{report.failed_count} fallidos"
            )
            if report.playlist_url:
                print(f"[ode] URL: {report.playlist_url}")
            return 0
        except Exception as exc:
            print(f"[ode] error: {exc}", file=sys.stderr)
            return 1

    if "--generate-icon" in args:
        idx = args.index("--generate-icon")
        out = args[idx + 1] if idx + 1 < len(args) else "assets/lilt.png"
        size = int(args[idx + 2]) if idx + 2 < len(args) else 512
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        _app = QGuiApplication([sys.argv[0]])
        save_icon_png(out, size)
        print(f"wrote {out}")
        return 0

    if "--preview" in args:
        idx = args.index("--preview")
        if idx + 1 >= len(args):
            print("error: --preview requires an output PNG path", file=sys.stderr)
            return 2
        out = args[idx + 1]
        song_time = float(args[idx + 2]) if idx + 2 < len(args) else 5.5
        width = int(float(args[idx + 3])) if idx + 3 < len(args) else 1512
        height = int(float(args[idx + 4])) if idx + 4 < len(args) else 982
        style_name = args[idx + 5] if idx + 5 < len(args) else "Constellation"
        style = LyricStyle.from_name(style_name)
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        _app = QGuiApplication([sys.argv[0]])
        render_preview(out, song_time=song_time, width=width, height=height, style=style)
        return 0

    # Normal GUI mode
    # On GNOME Wayland, core xdg_toplevel ignores WindowStaysOnTopHint and window positioning.
    # Using XWayland (xcb) when DISPLAY is present makes Floating Island & Always-on-Top work natively.
    if (
        "QT_QPA_PLATFORM" not in os.environ
        and os.environ.get("WAYLAND_DISPLAY")
        and os.environ.get("DISPLAY")
    ):
        os.environ["QT_QPA_PLATFORM"] = "xcb"

    app = QApplication([sys.argv[0]])
    app.setApplicationName("Ode")
    app.setDesktopFileName("ode")
    app.setQuitOnLastWindowClosed(False)

    # Allow Ctrl+C in terminal to quit cleanly
    signal.signal(signal.SIGINT, lambda *_: app.quit())

    settings = shared_settings()
    if "--style" in args:
        idx = args.index("--style")
        if idx + 1 < len(args):
            settings.set("lyricStyle", LyricStyle.from_name(args[idx + 1]).value)

    from .ui import LiltDesktopApp

    _desktop = LiltDesktopApp(
        settings=settings,
        start_demo="--demo" in args,
        start_fullscreen="--fullscreen" in args,
        start_overlay="--overlay" in args,
        start_island="--island" in args,
        start_playlists="--playlists" in args,
        use_tray="--no-tray" not in args,
    )
    # Keep reference alive & quit if no tray and window closes
    if _desktop.tray is None:
        app.setQuitOnLastWindowClosed(True)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
