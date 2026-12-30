"""Linux desktop services: Bluetooth audio latency detection and display sleep inhibition."""

from __future__ import annotations

import ctypes
import shutil
import subprocess
import sys


def pin_window_all_workspaces(win_id: int, above: bool = True) -> None:
    """Pins an X11/XWayland window to all virtual desktops (_NET_WM_DESKTOP=0xFFFFFFFF + STICKY)."""
    if not win_id or not sys.platform.startswith("linux"):
        return
    try:
        x11 = ctypes.cdll.LoadLibrary("libX11.so.6")
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x11.XDefaultRootWindow.restype = ctypes.c_ulong
        x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        x11.XInternAtom.restype = ctypes.c_ulong
        x11.XSendEvent.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.c_int,
            ctypes.c_long,
            ctypes.c_void_p,
        ]
        x11.XSendEvent.restype = ctypes.c_int
        x11.XFlush.argtypes = [ctypes.c_void_p]
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]

        dpy = x11.XOpenDisplay(None)
        if not dpy:
            return
        try:
            root = x11.XDefaultRootWindow(dpy)
            wm_desktop = x11.XInternAtom(dpy, b"_NET_WM_DESKTOP", 0)
            wm_state = x11.XInternAtom(dpy, b"_NET_WM_STATE", 0)
            sticky = x11.XInternAtom(dpy, b"_NET_WM_STATE_STICKY", 0)
            above_atom = x11.XInternAtom(dpy, b"_NET_WM_STATE_ABOVE", 0)

            class XClientMessageEvent(ctypes.Structure):
                _fields_ = [
                    ("type", ctypes.c_int),
                    ("serial", ctypes.c_ulong),
                    ("send_event", ctypes.c_int),
                    ("display", ctypes.c_void_p),
                    ("window", ctypes.c_ulong),
                    ("message_type", ctypes.c_ulong),
                    ("format", ctypes.c_int),
                    ("data", ctypes.c_long * 5),
                ]

            mask = (1 << 20) | (1 << 19)  # SubstructureRedirectMask | SubstructureNotifyMask
            messages = [
                (wm_desktop, 0xFFFFFFFF, 2, 0),
                (wm_state, 1, sticky, above_atom if above else 0),
            ]
            for msg_type, d0, d1, d2 in messages:
                ev = XClientMessageEvent()
                ev.type = 33  # ClientMessage
                ev.display = dpy
                ev.window = win_id
                ev.message_type = msg_type
                ev.format = 32
                ev.data[0] = d0
                ev.data[1] = d1
                ev.data[2] = d2
                x11.XSendEvent(dpy, root, 0, mask, ctypes.byref(ev))
            x11.XFlush(dpy)
        finally:
            x11.XCloseDisplay(dpy)
    except Exception:
        pass


def output_is_bluetooth() -> bool:
    """True when the default PipeWire/PulseAudio output sink is Bluetooth."""
    if shutil.which("pactl"):
        try:
            out = subprocess.check_output(
                ["pactl", "get-default-sink"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=1.0,
            ).strip().lower()
            if "bluez" in out or "bluetooth" in out:
                return True
        except Exception:
            pass
    if shutil.which("wpctl"):
        try:
            out = subprocess.check_output(
                ["wpctl", "inspect", "@DEFAULT_AUDIO_SINK@"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=1.0,
            ).lower()
            if "bluez" in out or "bluetooth" in out:
                return True
        except Exception:
            pass
    return False


class DisplayAwake:
    """Inhibits display idle sleep (D-Bus ScreenSaver on Linux, SetThreadExecutionState on Windows)."""

    def __init__(self) -> None:
        self._cookie: int | None = None
        self._bus = None

    def set(self, on: bool) -> None:
        if sys.platform == "win32":
            try:
                es_continuous = 0x80000000
                es_display_required = 0x00000002
                flags = (es_continuous | es_display_required) if on else es_continuous
                ctypes.windll.kernel32.SetThreadExecutionState(flags)
            except Exception:
                pass
            return
        if on and self._cookie is None:
            self._inhibit()
        elif not on and self._cookie is not None:
            self._uninhibit()

    def _inhibit(self) -> None:
        try:
            import dbus

            self._bus = dbus.SessionBus()
            obj = self._bus.get_object("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver")
            iface = dbus.Interface(obj, "org.freedesktop.ScreenSaver")
            self._cookie = int(iface.Inhibit("Ode", "Showing lyrics"))
        except Exception:
            self._cookie = None

    def _uninhibit(self) -> None:
        if self._cookie is None or self._bus is None:
            self._cookie = None
            return
        try:
            import dbus

            obj = self._bus.get_object("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver")
            iface = dbus.Interface(obj, "org.freedesktop.ScreenSaver")
            iface.UnInhibit(dbus.UInt32(self._cookie))
        except Exception:
            pass
        self._cookie = None
