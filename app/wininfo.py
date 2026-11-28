"""Win32 window/monitor helpers: which apps are on a given display."""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

import psutil

user32 = ctypes.WinDLL("user32", use_last_error=True)

MONITOR_DEFAULTTOPRIMARY = 1
MONITOR_DEFAULTTONEAREST = 2
MONITORINFOF_PRIMARY = 1
ENUM_CURRENT_SETTINGS = -1

user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.c_void_p, ctypes.c_void_p, wintypes.LPARAM]
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.c_void_p]
user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
user32.MonitorFromWindow.restype = wintypes.HMONITOR
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
user32.EnumDisplaySettingsW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p]
user32.EnumDisplaySettingsW.restype = wintypes.BOOL


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT), ("rcWork", RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]


class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32),
        ("dmSpecVersion", wintypes.WORD), ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD), ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        ("dmPositionX", ctypes.c_long), ("dmPositionY", ctypes.c_long),
        ("dmDisplayOrientation", wintypes.DWORD), ("dmDisplayFixedOutput", wintypes.DWORD),
        ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short), ("dmFormName", wintypes.WCHAR * 32),
        ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD), ("dmDisplayFrequency", wintypes.DWORD),
        ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
        ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
        ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD),
    ]


_monitor_cache: tuple[float, list[dict]] | None = None
_display_cache: tuple[float, dict] | None = None


def _monitors_raw() -> list[dict]:
    global _monitor_cache
    now = time.time()
    if _monitor_cache and now - _monitor_cache[0] < 10:
        return _monitor_cache[1]
    monitors: list[dict] = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                       ctypes.POINTER(RECT), wintypes.LPARAM)

    def callback(hmonitor, _hdc, _rect, _data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if not user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            return True
        width = max(0, info.rcMonitor.right - info.rcMonitor.left)
        height = max(0, info.rcMonitor.bottom - info.rcMonitor.top)
        hz = 0
        mode = DEVMODEW()
        mode.dmSize = ctypes.sizeof(DEVMODEW)
        if user32.EnumDisplaySettingsW(info.szDevice, ENUM_CURRENT_SETTINGS, ctypes.byref(mode)):
            width = int(mode.dmPelsWidth) or width
            height = int(mode.dmPelsHeight) or height
            hz = int(mode.dmDisplayFrequency)
        monitors.append({
            "handle": hmonitor,
            "device": info.szDevice,
            "primary": bool(info.dwFlags & MONITORINFOF_PRIMARY),
            "bounds": (info.rcMonitor.left, info.rcMonitor.top,
                       info.rcMonitor.right, info.rcMonitor.bottom),
            "width": width,
            "height": height,
            "hz": hz,
        })
        return True

    user32.EnumDisplayMonitors(0, None, callback_type(callback), 0)
    monitors.sort(key=lambda m: (m["bounds"][0], m["bounds"][1]))
    for index, monitor in enumerate(monitors):
        monitor["index"] = index
        monitor["label"] = "PRIMARY" if monitor["primary"] else f"DISPLAY {index + 1}"
    _monitor_cache = (now, monitors)
    return monitors


def list_monitors() -> list[dict]:
    return [{key: value for key, value in m.items() if key != "handle"} for m in _monitors_raw()]


def primary_display() -> dict:
    global _display_cache
    now = time.time()
    if _display_cache and now - _display_cache[0] < 10:
        return _display_cache[1]
    monitors = _monitors_raw()
    primary = next((m for m in monitors if m["primary"]), monitors[0] if monitors else None)
    result = {
        "width": primary["width"] if primary else 0,
        "height": primary["height"] if primary else 0,
        "hz": primary["hz"] if primary else 0,
        "device": primary["device"] if primary else "",
        "index": primary["index"] if primary else None,
    }
    _display_cache = (now, result)
    return result


def screen_index(value: str | int | None = "primary") -> int:
    monitors = _monitors_raw()
    if not monitors:
        return 0
    if value == "primary" or value is None:
        return next((m["index"] for m in monitors if m["primary"]), 0)
    try:
        wanted = int(value)
    except (TypeError, ValueError):
        wanted = 0
    return max(0, min(len(monitors) - 1, wanted))


def screen_info(value: str | int | None = "primary") -> dict | None:
    monitors = _monitors_raw()
    index = screen_index(value)
    for monitor in monitors:
        if monitor["index"] == index:
            return {k: v for k, v in monitor.items() if k != "handle"}
    return None


def pids_on_monitor(index: int,
                    exclude_titles: tuple[str, ...] = ("ENDFIELD // SYSTEM MONITOR",),
                    exclude_names: tuple[str, ...] = ("explorer.exe", "dwm.exe", "searchhost.exe",
                                                      "shellexperiencehost.exe", "textinputhost.exe")) -> set[int]:
    monitors = _monitors_raw()
    if not monitors:
        return set()
    monitor = next((m for m in monitors if m["index"] == index), monitors[0])
    hmon = monitor["handle"]
    result: set[int] = set()
    excluded = {name.lower() for name in exclude_names}

    def callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        rect = RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return True
        if rect.right - rect.left <= 1 or rect.bottom - rect.top <= 1:
            return True
        if user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST) != hmon:
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        title_buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title_buf, length + 1)
        title = title_buf.value
        if any(marker.lower() in title.lower() for marker in exclude_titles):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return True
        try:
            name = psutil.Process(pid.value).name().lower()
        except Exception:
            name = ""
        if name in excluded:
            return True
        result.add(int(pid.value))
        return True

    enum_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(enum_type(callback), 0)
    return result


def primary_pids(exclude_titles: tuple[str, ...] = ("ENDFIELD // SYSTEM MONITOR",),
                 exclude_names: tuple[str, ...] = ("explorer.exe", "dwm.exe", "searchhost.exe",
                                                   "shellexperiencehost.exe", "textinputhost.exe")) -> set[int]:
    return pids_on_monitor(screen_index("primary"), exclude_titles, exclude_names)
