"""Probe MSI Afterburner MAHM shared memory (v2 layout)."""
import ctypes
import struct
from ctypes import wintypes

MAX_PATH = 260
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenFileMappingW.restype = wintypes.HANDLE
k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
k32.MapViewOfFile.restype = ctypes.c_void_p
k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
k32.CloseHandle.argtypes = [wintypes.HANDLE]

FILE_MAP_READ = 0x0004
h = k32.OpenFileMappingW(FILE_MAP_READ, False, "MAHMSharedMemory")
if not h:
    print("NO_MAPPING err=%d" % ctypes.get_last_error())
    raise SystemExit(2)
base = k32.MapViewOfFile(h, FILE_MAP_READ, 0, 0, 0)
if not base:
    print("MAP_FAILED err=%d" % ctypes.get_last_error())
    raise SystemExit(2)

hdr = struct.unpack("<8I", ctypes.string_at(base, 32))
sig, ver, hsize, nent, esize, t, ngpu, gsize = hdr
print("header sig=%08X (%s) ver=%08X hsize=%d entries=%d esize=%d time=%d gpus=%d gsize=%d" % (
    sig, struct.pack("<I", sig), ver, hsize, nent, esize, t, ngpu, gsize))

if sig != 0x4D41484D:
    print("signature is not MAHM")
    raise SystemExit(3)

data = ctypes.string_at(base, hsize + nent * esize + ngpu * gsize)

def cstr(off):
    raw = bytes(data[off:off + MAX_PATH])
    raw = raw.split(b"\x00", 1)[0]
    for enc in ("utf-8", "mbcs", "latin-1"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("latin-1", "replace")

print("\n-- entries --")
for i in range(nent):
    off = hsize + i * esize
    name = cstr(off)
    units = cstr(off + MAX_PATH)
    loc = cstr(off + 2 * MAX_PATH)
    val, vmin, vmax = struct.unpack_from("<3f", data, off + 5 * MAX_PATH)
    flags, gpu, sid = struct.unpack_from("<3I", data, off + 5 * MAX_PATH + 12)
    print("%3d gpu=%-2s id=0x%03X flags=%X  %-34s %-8s = %10.3f  [%.1f..%.1f]  loc=%s" % (
        i, "G" if gpu != 0xFFFFFFFF else "-", sid, flags, name, units, val, vmin, vmax, loc))

print("\n-- gpu entries --")
for i in range(ngpu):
    off = hsize + nent * esize + i * gsize
    gid = cstr(off)
    family = cstr(off + MAX_PATH)
    device = cstr(off + 2 * MAX_PATH)
    driver = cstr(off + 3 * MAX_PATH)
    bios = cstr(off + 4 * MAX_PATH)
    mem = struct.unpack_from("<I", data, off + 5 * MAX_PATH)[0]
    print("%d: id=%s family=%s device=%s driver=%s bios=%s mem_kb=%d" % (i, gid, family, device, driver, bios, mem))

k32.UnmapViewOfFile(base)
k32.CloseHandle(h)
