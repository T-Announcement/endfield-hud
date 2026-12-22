"""Reader for RTSS v2 shared memory: per-application real-time framerate.

Only applications with a visible window on the selected display are eligible, so
the full-screen HUD on the secondary display can never be mistaken for the game.
"""
from __future__ import annotations

import ctypes
import struct
import time
from ctypes import wintypes

from .text import decode_windows_text

MAPPING_NAME = "RTSSSharedMemoryV2"
RTSS_SIGNATURE = 0x52545353  # 'RTSS'
FILE_MAP_READ = 0x0004
MAX_PATH = 260

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenFileMappingW.restype = wintypes.HANDLE
_k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_k32.MapViewOfFile.restype = ctypes.c_void_p
_k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
_k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
_k32.UnmapViewOfFile.restype = wintypes.BOOL
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.GetTickCount64.restype = ctypes.c_ulonglong


def _basename(path: str) -> str:
    return path.replace("/", "\\").split("\\")[-1]


class Rtss:
    source = "RTSS"

    def __init__(self, ignore: list[str] | None = None):
        self.ignore = {x.lower() for x in (ignore or [])}
        self._last: dict | None = None
        self._last_at = 0.0

    def read(self, primary_pids: set[int] | None = None) -> dict:
        handle = _k32.OpenFileMappingW(FILE_MAP_READ, False, MAPPING_NAME)
        if not handle:
            return {"ok": False, "reason": "RTSS shared memory not found"}
        base = _k32.MapViewOfFile(handle, FILE_MAP_READ, 0, 0, 80)
        if not base:
            _k32.CloseHandle(handle)
            return {"ok": False, "reason": "MapViewOfFile failed"}
        try:
            header = struct.unpack("<20I", ctypes.string_at(base, 80))
            signature, version = header[0], header[1]
            app_entry_size, app_arr_offset, app_arr_size = header[2], header[3], header[4]
            last_fg = header[16]
            if signature != RTSS_SIGNATURE:
                return {"ok": False, "reason": f"bad RTSS signature 0x{signature:08X}"}
            if not (284 <= app_entry_size <= 2_000_000 and 0 <= app_arr_size <= 256 and 80 <= app_arr_offset <= 64*1024*1024):
                return {"ok": False, "reason": "unexpected RTSS layout"}

            # Let Windows validate the declared length. Read just the prefix
            # of each live entry, not a new 3 MiB bytes object every second.
            _k32.UnmapViewOfFile(base)
            span = app_arr_offset + app_entry_size * app_arr_size
            base = _k32.MapViewOfFile(handle, FILE_MAP_READ, 0, 0, span)
            if not base:
                return {"ok": False, "reason": "RTSS table unavailable"}
            apps = base + app_arr_offset
            tick = _k32.GetTickCount64() & 0xFFFFFFFF
            candidates = []
            for i in range(app_arr_size):
                address = apps + i * app_entry_size
                if not ctypes.c_uint32.from_address(address).value:
                    continue
                prefix = ctypes.string_at(address, 284)
                pid = struct.unpack_from("<I", prefix)[0]
                if not pid:
                    continue
                name = decode_windows_text(prefix[4:4 + MAX_PATH])
                flags, t0, t1, frames, frame_time = struct.unpack_from("<5I", prefix, 264)
                if t1 == 0 or frames == 0:
                    continue
                age = (tick - t1) & 0xFFFFFFFF
                if age > 0x80000000:
                    age = 0
                if age > 5000:
                    continue
                if 100 <= frame_time <= 1_000_000:
                    fps = 1_000_000.0 / frame_time
                elif t1 > t0:
                    fps = 1000.0 * frames / (t1 - t0)
                else:
                    continue
                if not (0.5 <= fps <= 1000.0):
                    continue
                exe = _basename(name)
                if exe.lower() in self.ignore:
                    continue
                candidates.append({
                    "index": i, "pid": pid, "name": exe, "fps": fps,
                    "frame_ms": 1000.0 / fps, "age_ms": age, "t1": t1,
                })

            primary_mode = primary_pids is not None
            if primary_mode:
                candidates = [c for c in candidates if c["pid"] in primary_pids]

            if candidates:
                chosen = None
                if 0 <= last_fg < app_arr_size:
                    for candidate in candidates:
                        if candidate["index"] == last_fg:
                            chosen = candidate
                            break
                if chosen is None:
                    chosen = max(candidates, key=lambda c: c["t1"])
                result = self._result(chosen)
                result["primary"] = primary_mode
                self._last = result
                self._last_at = time.monotonic()
                return result

            reason = "no 3D application on the selected display" if primary_mode else "no active 3D application"
            if self._last and (time.monotonic() - self._last_at) < 10.0:
                if primary_pids is None or self._last.get("pid") in primary_pids:
                    held = dict(self._last)
                    held["stale"] = True
                    held["reason"] = reason
                    return held
            return {"ok": False, "reason": reason, "primary": primary_mode}
        finally:
            if base:
                _k32.UnmapViewOfFile(base)
            _k32.CloseHandle(handle)

    @staticmethod
    def _result(candidate: dict) -> dict:
        return {
            "ok": True,
            "fps": round(candidate["fps"], 1),
            "frame_ms": round(candidate["frame_ms"], 2),
            "app": candidate["name"],
            "pid": candidate["pid"],
            "age_ms": int(candidate["age_ms"]),
            "source": "RTSS",
            "stale": False,
        }
