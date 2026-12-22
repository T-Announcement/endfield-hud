"""Native secondary-screen host, using the system's WebView2 Runtime."""
from __future__ import annotations

import ctypes as c
from concurrent.futures import ThreadPoolExecutor
import logging
import os
from pathlib import Path

from .display import pick_screen, set_dpi_awareness

LOG = logging.getLogger("endfield.panel")
NATIVE = Path(__file__).resolve().parent.parent / "tools" / "panel"


class BrowserExited(OSError):
    """The runtime exited unexpectedly while its owner was still open."""


POLL = c.WINFUNCTYPE(c.c_int)
FLAGS = ("--autoplay-policy=no-user-gesture-required --renderer-process-limit=1 "
         '--js-flags="--optimize-for-size --max-old-space-size=128 --max-semi-space-size=4" '
         "--disk-cache-size=8388608 "
         "--disable-background-networking --disable-extensions")


def fitted_scale(monitor: dict) -> float:
    x, y, r, b = monitor["bounds"]
    w, h = r - x, b - y
    dpi_x, dpi_y = c.c_uint(96), c.c_uint(96)
    c.windll.shcore.GetDpiForMonitor(c.c_void_p(monitor["handle"]), 0, c.byref(dpi_x), c.byref(dpi_y))
    native = dpi_x.value / 96
    return layout_scale(w, h, native)


def layout_scale(width, height, native):
    """Keep the original logical layout without changing Windows DPI."""
    if width <= height:
        return min(native, max(.5, min(width/800, height/1280)))
    return min(native, max(.5, min(width/1344, height/840)))


def run_panel(cfg, url, profile, stopped, flags=FLAGS):
    # Driver APIs may have initialized the launcher's COM apartment as MTA.
    # The WebView and its message pump must stay on a fresh STA.
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="panel-sta") as ui:
        ui.submit(_run_ui, cfg, url, profile, stopped, flags).result()


def _geometry(cfg):
    set_dpi_awareness()
    display = cfg.get("display") or {}
    monitor = pick_screen(display.get("mode", "secondary"))
    left, top, right, bottom = monitor["bounds"]
    factor = _scale(display, monitor)
    return monitor, left, top, right, bottom, factor


def _scale(display, monitor):
    factor = display.get("panel_scale", "auto")
    if factor == "auto":
        factor = fitted_scale(monitor)
    elif factor == "system":
        factor = 0
    else:
        try:
            factor = max(.5, min(3., float(factor)))
        except (TypeError, ValueError):
            factor = fitted_scale(monitor)
    return factor


def _run_ui(cfg, url, profile, stopped, flags):
    monitor, left, top, right, bottom, factor = _geometry(cfg)
    LOG.info("WebView2 bounds=%s scale=%s", monitor["bounds"], factor)
    loader = c.WinDLL(str(NATIVE / "WebView2Loader.dll"))
    lib = c.WinDLL(str(NATIVE / "panel.dll"))
    run = lib.RunPanel
    run.restype = c.c_long
    run.argtypes = [c.c_wchar_p, c.c_wchar_p, c.c_void_p, c.c_int, c.c_int,
                    c.c_int, c.c_int, c.c_double, POLL]
    key = "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"
    previous = os.environ.get(key)
    reposition = lib.PlacePanel
    reposition.argtypes = [c.c_int, c.c_int, c.c_int, c.c_int, c.c_double]
    reposition.restype = None
    last = (left, top, right, bottom, factor)
    ticks = 0

    def poll():
        nonlocal last, ticks
        if stopped():
            return True
        ticks += 1
        if ticks % 12 == 0:
            try:
                _, x, y, r, b, f = _geometry(cfg)
                if last != (x, y, r, b, f):
                    reposition(x, y, r-x, b-y, f)
                    last = (x, y, r, b, f)
            except (RuntimeError, OSError):
                pass  # Windows can briefly report zero displays at hot-plug.
        return False
    try:
        os.environ[key] = flags
        status = run(url, str(profile), loader.CreateCoreWebView2EnvironmentWithOptions,
                     left, top, right-left, bottom-top, factor, POLL(poll))
    finally:
        if previous is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = previous
    if status & 0xffffffff == 0x80004004:
        raise BrowserExited("WebView2 browser process exited")
    if status < 0:
        raise OSError("WebView2 error 0x%08x" % (status & 0xffffffff))
