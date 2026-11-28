"""Probe RTSS v2 shared memory for per-application framerate."""
import ctypes
import struct
import time
from ctypes import wintypes

MAX_PATH = 260
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenFileMappingW.restype = wintypes.HANDLE
k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
k32.MapViewOfFile.restype = ctypes.c_void_p
k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
k32.CloseHandle.argtypes = [wintypes.HANDLE]
u32 = ctypes.WinDLL("user32")
u32.GetForegroundWindow.restype = wintypes.HWND

FILE_MAP_READ = 0x0004
h = k32.OpenFileMappingW(FILE_MAP_READ, False, "RTSSSharedMemoryV2")
print("handle", h, "err", ctypes.get_last_error())
if not h:
    raise SystemExit(2)
base = k32.MapViewOfFile(h, FILE_MAP_READ, 0, 0, 0)
if not base:
    print("MAP_FAILED", ctypes.get_last_error())
    raise SystemExit(3)

hdr = ctypes.string_at(base, 128)
vals = struct.unpack_from("<20I", hdr, 0)
print("sig=%08X ver=%08X appEntrySize=%d appArrOffset=%d appArrSize=%d osdEntrySize=%d osdArrOffset=%d osdArrSize=%d" % (
    vals[0], vals[1], vals[2], vals[3], vals[4], vals[5], vals[6], vals[7]))
print("osdFrame=%d busy=%d lastFg=%d lastFgPid=%d" % (vals[8], vals[9], vals[16], vals[17]))

app_size, app_off, app_n = vals[2], vals[3], vals[4]
if 0 < app_size < 1_000_000 and 0 < app_n <= 256:
    buf = ctypes.string_at(base + app_off, app_size * app_n)
    now = time.time()
    print("\n-- apps --")
    for i in range(app_n):
        off = i * app_size
        pid, = struct.unpack_from("<I", buf, off)
        if pid == 0:
            continue
        name = buf[off + 4:off + 4 + MAX_PATH].split(b"\x00", 1)[0].decode("mbcs", "replace")
        flags, t0, t1, frames, ftime = struct.unpack_from("<5I", buf, off + 264)
        fps = 1_000_000.0 / ftime if 100 <= ftime <= 1_000_000 else (1000.0 * frames / (t1 - t0) if t1 > t0 else 0.0)
        age = now - (t1 / 1000.0 if t1 else 0)
        print("%2d pid=%-6d %-32s flags=%X fps=%7.2f ftime=%6dus frames=%4d age=%5.1fs" % (
            i, pid, name, flags, fps, ftime, frames, age))
else:
    print("bad app array")

k32.UnmapViewOfFile(base)
k32.CloseHandle(h)
