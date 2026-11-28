"""Monitor selection, browser launch and borderless window placement."""
from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import time
from ctypes import wintypes
from pathlib import Path

LOG = logging.getLogger("endfield.display")
HUD_TITLE = "ENDFIELD // SYSTEM MONITOR"

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.c_void_p, ctypes.c_void_p, wintypes.LPARAM]
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.c_void_p]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, ctypes.c_uint]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
try:
    user32.GetWindowLongPtrW.restype = ctypes.c_longlong
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowLongPtrW.restype = ctypes.c_longlong
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_longlong]
except Exception:  # pragma: no cover - very old Windows
    pass


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT), ("rcWork", RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]


def set_dpi_awareness() -> None:
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def list_monitors() -> list[dict]:
    set_dpi_awareness()
    monitors: list[dict] = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                       ctypes.POINTER(RECT), wintypes.LPARAM)

    def callback(hmonitor, _hdc, _rect, _data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            monitors.append({
                "handle": hmonitor,
                "device": info.szDevice,
                "primary": bool(info.dwFlags & 1),
                "bounds": (info.rcMonitor.left, info.rcMonitor.top, info.rcMonitor.right, info.rcMonitor.bottom),
                "work": (info.rcWork.left, info.rcWork.top, info.rcWork.right, info.rcWork.bottom),
            })
        return True

    user32.EnumDisplayMonitors(0, None, callback_type(callback), 0)
    monitors.sort(key=lambda m: (m["bounds"][0], m["bounds"][1]))
    return monitors


def pick_screen(mode: str | int = "secondary") -> dict:
    monitors = list_monitors()
    if not monitors:
        raise RuntimeError("no monitors detected")
    if mode == "primary":
        for monitor in monitors:
            if monitor["primary"]:
                return monitor
        return monitors[0]
    if isinstance(mode, int):
        return monitors[max(0, min(len(monitors) - 1, mode))]
    secondary = [m for m in monitors if not m["primary"]]
    if not secondary:
        return monitors[0]
    return max(secondary, key=lambda m: (m["bounds"][2] - m["bounds"][0]) * (m["bounds"][3] - m["bounds"][1]))


def find_browser(cfg: dict) -> str:
    choice = str(cfg.get("display", {}).get("browser") or "auto").lower()
    candidates = []
    if choice not in ("auto", "chrome", "edge"):
        candidates.append(Path(choice))
    if choice in ("auto", "chrome"):
        candidates += [
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
            Path.home() / r"AppData\Local\Google\Chrome\Application\chrome.exe",
        ]
    if choice in ("auto", "edge"):
        candidates += [
            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise FileNotFoundError("Chrome/Edge not found")


def _title(hwnd) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def find_window(title_part: str = HUD_TITLE, pid: int | None = None) -> int | None:
    result = []

    def callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        title = _title(hwnd)
        if title_part.lower() not in title.lower():
            return True
        if pid is not None:
            window_pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
            if window_pid.value != pid:
                return True
        rect = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        # -32000 is Windows' minimized-window placeholder; ignore leftovers there.
        if rect.left <= -30000 or rect.top <= -30000 or rect.right <= rect.left:
            return True
        result.append(hwnd)
        return True

    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
    enum_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(enum_type(callback), 0)
    return result[0] if result else None


def _strip_frame(hwnd) -> None:
    GWL_STYLE = -16
    WS_CAPTION = 0x00C00000
    WS_THICKFRAME = 0x00040000
    WS_BORDER = 0x00800000
    style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
    style = (style & ~WS_CAPTION & ~WS_THICKFRAME & ~WS_BORDER) & 0xFFFFFFFF
    user32.SetWindowLongPtrW(hwnd, GWL_STYLE, style)


def place_window(hwnd, bounds: tuple[int, int, int, int], no_activate: bool = True) -> bool:
    left, top, right, bottom = bounds
    _strip_frame(hwnd)
    flags = 0x0020 | 0x0040  # SWP_FRAMECHANGED | SWP_SHOWWINDOW
    if no_activate:
        flags |= 0x0010  # SWP_NOACTIVATE
    user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
    return bool(user32.SetWindowPos(hwnd, wintypes.HWND(0), left, top, right - left, bottom - top, flags))


def focus_window(hwnd) -> None:
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)


def browser_args(cfg: dict, port: int, screen: dict) -> tuple[list[str], Path]:
    root = Path(__file__).resolve().parent.parent
    raw_profile = str(cfg.get("display", {}).get("browser_profile") or "%LOCALAPPDATA%\\EndfieldHUD\\browser")
    profile = Path(os.path.expandvars(raw_profile))
    if not profile.is_absolute():
        profile = root / profile
    # Do not pre-create this directory: Chrome must create it itself, otherwise a
    # sandboxed ACL on the parent can make the profile unusable.
    left, top, right, bottom = screen["bounds"]
    url = f"http://127.0.0.1:{port}/"
    args = [
        f"--app={url}",
        f"--user-data-dir={profile}",
        f"--window-position={left},{top}",
        f"--window-size={right - left},{bottom - top}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-session-crashed-bubble",
        "--disable-features=Translate,MediaRouter",
        "--disable-background-timer-throttling",
        "--disable-renderer-backgrounding",
        "--disable-backgrounding-occluded-windows",
        "--autoplay-policy=no-user-gesture-required",
    ]
    if cfg.get("display", {}).get("fullscreen", True):
        args.append("--start-fullscreen")
    return args, profile


def open_hud(cfg: dict, port: int, no_activate: bool = True) -> dict:
    existing = find_window(HUD_TITLE)
    if existing:
        focus_window(existing)
        LOG.info("focused existing HUD window hwnd=%s", existing)
        return {"mode": "focus", "hwnd": existing}

    mode = cfg.get("display", {}).get("mode", "secondary")
    screen = pick_screen(mode)
    browser = find_browser(cfg)
    args, profile = browser_args(cfg, port, screen)
    LOG.info("launching %s on %s bounds=%s", browser, screen["device"], screen["bounds"])
    # Do not force a minimized/hidden startup: Chrome silently exits for some
    # app-mode + STARTUPINFO combinations.  The window is re-styled and placed below.
    proc = subprocess.Popen([browser] + args, cwd=str(Path(browser).parent), close_fds=True)

    hwnd = None
    deadline = time.time() + 12
    while time.time() < deadline:
        hwnd = find_window(HUD_TITLE, pid=proc.pid) or find_window(HUD_TITLE)
        if hwnd:
            break
        time.sleep(0.4)
    if hwnd:
        place_window(hwnd, screen["bounds"], no_activate=no_activate)
        LOG.info("placed HUD hwnd=%s bounds=%s", hwnd, screen["bounds"])
        return {"mode": "launch", "hwnd": hwnd, "screen": screen, "browser": browser, "profile": str(profile)}
    LOG.warning("browser launched but HUD window was not found in time")
    return {"mode": "launch-unplaced", "screen": screen, "browser": browser, "profile": str(profile)}


def print_plan(cfg: dict) -> None:
    monitors = list_monitors()
    screen = pick_screen(cfg.get("display", {}).get("mode", "secondary"))
    browser = find_browser(cfg)
    args, profile = browser_args(cfg, int(cfg.get("port", 8765)), screen)
    print("monitors:")
    for monitor in monitors:
        print(f"  {monitor['device']} primary={monitor['primary']} bounds={monitor['bounds']} work={monitor['work']}")
    print(f"chosen: {screen['device']} {screen['bounds']}")
    print(f"browser: {browser}")
    print(f"profile: {profile}")
    print("args: " + " ".join(args))


if __name__ == "__main__":
    import argparse
    from .config import load_config

    parser = argparse.ArgumentParser()
    parser.add_argument("--print-plan", action="store_true")
    args = parser.parse_args()
    cfg = load_config()
    if args.print_plan:
        print_plan(cfg)
