"""Check optional monitoring providers without starting any programs."""
import ctypes
from ctypes import wintypes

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


def ensure_sources(cfg: dict, log=print) -> dict:
    return {"mahm": mapping_exists(MAHM_MAPPING), "rtss": mapping_exists(RTSS_MAPPING)}
