"""Start MSI Afterburner / RTSS when needed (never modifies their settings)."""
from __future__ import annotations

import ctypes
import subprocess
import time
from ctypes import wintypes
from pathlib import Path

import psutil

from .mahm import MAPPING_NAME as MAHM_MAPPING
from .rtss import MAPPING_NAME as RTSS_MAPPING

FILE_MAP_READ = 0x0004
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenFileMappingW.restype = wintypes.HANDLE
_k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


def mapping_exists(name: str) -> bool:
    handle = _k32.OpenFileMappingW(FILE_MAP_READ, False, name)
    if handle:
        _k32.CloseHandle(handle)
        return True
    return False


def _process_running(exe_name: str) -> bool:
    """Toolhelp snapshot is used because a restricted process token may hide processes from psutil."""
    TH32CS_SNAPPROCESS = 0x00000002
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snapshot or snapshot == INVALID_HANDLE_VALUE:
        return _process_running_psutil(exe_name)
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            if (entry.szExeFile or "").lower() == exe_name.lower():
                return True
            ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return False


def _process_running_psutil(exe_name: str) -> bool:
    for proc in psutil.process_iter(["name"]):
        try:
            if (proc.info["name"] or "").lower() == exe_name.lower():
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return False


def _launch_minimized(exe: Path, log=print) -> bool:
    if not exe.exists():
        log("dependency missing: %s", exe)
        return False
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 6  # SW_MINIMIZE
    try:
        subprocess.Popen([str(exe)], cwd=str(exe.parent), startupinfo=startup,
                         close_fds=True, creationflags=0)
        return True
    except Exception as exc:  # noqa: BLE001
        log("failed to launch %s: %s", exe, exc)
        return False


def ensure_sources(cfg: dict, log=print) -> dict:
    """Returns {'started': [...], 'mahm': bool, 'rtss': bool}.

    The previous HUD process may still be tearing down when this starts, so the
    launch decision is retried a few times instead of being made once.
    """
    started: list[str] = []
    ab_cfg = cfg.get("afterburner", {})
    if not ab_cfg.get("auto_start", True):
        return {"started": started, "mahm": mapping_exists(MAHM_MAPPING),
                "rtss": mapping_exists(RTSS_MAPPING)}

    rtss_dir = Path(ab_cfg.get("rtss_dir") or "")
    ab_dir = Path(ab_cfg.get("install_dir") or "")
    rtss_exe = rtss_dir / "RTSS.exe"
    ab_exe = ab_dir / "MSIAfterburner.exe"

    for attempt in range(3):
        if not mapping_exists(RTSS_MAPPING) and not _process_running("RTSS.exe"):
            if _launch_minimized(rtss_exe, log):
                started.append("RTSS")
                log("started RTSS minimized (attempt %d)", attempt + 1)
        time.sleep(1.0)
        if not mapping_exists(MAHM_MAPPING) and not _process_running("MSIAfterburner.exe"):
            if _launch_minimized(ab_exe, log):
                started.append("MSI Afterburner")
                log("started MSI Afterburner minimized (attempt %d)", attempt + 1)

        deadline = time.time() + 10
        while time.time() < deadline:
            if mapping_exists(MAHM_MAPPING):
                break
            time.sleep(1.0)
        if mapping_exists(MAHM_MAPPING) and mapping_exists(RTSS_MAPPING):
            break
        if attempt < 2:
            time.sleep(2.0)

    return {
        "started": started,
        "mahm": mapping_exists(MAHM_MAPPING),
        "rtss": mapping_exists(RTSS_MAPPING),
    }
