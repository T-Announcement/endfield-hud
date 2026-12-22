"""Reader for MSI Afterburner's MAHM shared memory (v2 layout)."""
from __future__ import annotations

import ctypes
import math
import struct
from ctypes import wintypes

from .text import decode_windows_text

MAX_PATH = 260
MAHM_SIGNATURE = 0x4D41484D  # 'MAHM'
MAPPING_NAME = "MAHMSharedMemory"
FILE_MAP_READ = 0x0004

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenFileMappingW.restype = wintypes.HANDLE
_k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_k32.MapViewOfFile.restype = ctypes.c_void_p
_k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
_k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
_k32.UnmapViewOfFile.restype = wintypes.BOOL
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


def _decode(raw: bytes) -> str:
    return decode_windows_text(raw)


def _clean_float(value: float):
    if not math.isfinite(value) or abs(value) > 1e30:
        return None
    return float(value)


class Mahm:
    """One-shot MAHM reader. Every call re-opens the mapping so an AB restart is picked up."""

    source = "MSI Afterburner"

    def read(self) -> dict:
        handle = _k32.OpenFileMappingW(FILE_MAP_READ, False, MAPPING_NAME)
        if not handle:
            return {"ok": False, "reason": "MAHM mapping not found (MSI Afterburner not running?)"}
        base = _k32.MapViewOfFile(handle, FILE_MAP_READ, 0, 0, 32)
        if not base:
            _k32.CloseHandle(handle)
            return {"ok": False, "reason": "MapViewOfFile failed"}
        try:
            header = struct.unpack("<8I", ctypes.string_at(base, 32))
            signature, version, header_size, num_entries, entry_size, poll_time, num_gpus, gpu_entry_size = header
            if signature != MAHM_SIGNATURE:
                return {"ok": False, "reason": f"bad MAHM signature 0x{signature:08X}"}
            if not (16 <= header_size <= 256 and 0 < num_entries <= 512 and 5 * MAX_PATH + 24 <= entry_size <= 4096):
                return {"ok": False, "reason": "unexpected MAHM header layout"}
            if not (0 <= num_gpus <= 16 and (not num_gpus or 5 * MAX_PATH + 4 <= gpu_entry_size <= 4096)):
                return {"ok": False, "reason": "unexpected MAHM GPU layout"}

            total = header_size + num_entries * entry_size + num_gpus * gpu_entry_size
            _k32.UnmapViewOfFile(base)
            base = _k32.MapViewOfFile(handle, FILE_MAP_READ, 0, 0, total)
            if not base:
                return {"ok": False, "reason": "MAHM table unavailable"}
            data = ctypes.string_at(base, total)

            entries = []
            for i in range(num_entries):
                off = header_size + i * entry_size
                name = _decode(data[off:off + MAX_PATH])
                units = _decode(data[off + MAX_PATH:off + 2 * MAX_PATH])
                value, vmin, vmax = struct.unpack_from("<3f", data, off + 5 * MAX_PATH)
                flags, gpu, src_id = struct.unpack_from("<3I", data, off + 5 * MAX_PATH + 12)
                entries.append({
                    "name": name,
                    "units": units,
                    "value": _clean_float(value),
                    "min": _clean_float(vmin),
                    "max": _clean_float(vmax),
                    "flags": flags,
                    "gpu": None if gpu == 0xFFFFFFFF else int(gpu),
                    "id": int(src_id),
                })

            gpus = []
            gpu_base = header_size + num_entries * entry_size
            for i in range(num_gpus):
                off = gpu_base + i * gpu_entry_size
                gpus.append({
                    "id": _decode(data[off:off + MAX_PATH]),
                    "family": _decode(data[off + MAX_PATH:off + 2 * MAX_PATH]),
                    "device": _decode(data[off + 2 * MAX_PATH:off + 3 * MAX_PATH]),
                    "driver": _decode(data[off + 3 * MAX_PATH:off + 4 * MAX_PATH]),
                    "bios": _decode(data[off + 4 * MAX_PATH:off + 5 * MAX_PATH]),
                    "mem_kb": struct.unpack_from("<I", data, off + 5 * MAX_PATH)[0],
                })

            return {
                "ok": True,
                "version": version,
                "time": poll_time,
                "entries": entries,
                "gpus": gpus,
            }
        finally:
            if base:
                _k32.UnmapViewOfFile(base)
            _k32.CloseHandle(handle)

    @staticmethod
    def find(entries: list[dict], name: str | None = None, src_id: int | None = None,
             global_only: bool = False) -> dict | None:
        for entry in entries:
            if name is not None and entry["name"] != name:
                continue
            if src_id is not None and entry["id"] != src_id:
                continue
            if global_only and entry["gpu"] is not None:
                continue
            return entry
        return None
