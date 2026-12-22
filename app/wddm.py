"""In-process fallback for Intel, AMD and other WDDM adapters on Windows.

Match engines and dedicated bytes to the same DXGI LUID. Integrated shared
memory isn't dedicated VRAM. Missing counters must never read as zero load.
"""
import ctypes as c
import re
import uuid

UINT = c.c_uint32
PTR = c.c_void_p
MORE_DATA = 0x800007D2


class Description(c.Structure):
    _fields_ = [
        ("name", c.c_wchar * 128), ("vendor", UINT), ("device", UINT),
        ("subsystem", UINT), ("revision", UINT), ("dedicated", c.c_size_t),
        ("system", c.c_size_t), ("shared", c.c_size_t),
        ("low", UINT), ("high", UINT), ("flags", UINT),
    ]


class Value(c.Structure):
    _fields_ = [("status", UINT), ("number", c.c_double)]


class Item(c.Structure):
    _fields_ = [("name", c.c_wchar_p), ("value", Value)]


def _method(obj, slot, *types):
    table = c.cast(obj, c.POINTER(c.POINTER(PTR))).contents
    return c.WINFUNCTYPE(c.c_long, PTR, *types)(table[slot])


def adapters():
    # IDXGIFactory1::EnumAdapters1 and IDXGIAdapter1::GetDesc1.
    create = c.WinDLL("dxgi.dll", winmode=0x800).CreateDXGIFactory1
    iid = uuid.UUID("770aae78-f26f-4dba-a829-253c83d1b387").bytes_le
    factory = PTR()
    if create(iid, c.byref(factory)) != 0:
        return []
    result = []
    try:
        enum = _method(factory, 12, UINT, c.POINTER(PTR))
        for index in range(32):
            adapter = PTR()
            if enum(factory, index, c.byref(adapter)) != 0:
                break
            try:
                desc = Description()
                get_desc = _method(adapter, 10, c.POINTER(Description))
                if get_desc(adapter, c.byref(desc)) == 0 and not desc.flags & 2:
                    tag = f"luid_0x{desc.high:08x}_0x{desc.low:08x}_"
                    result.append((desc.dedicated, desc.name, tag))
            finally:
                _method(adapter, 2)(adapter)
    finally:
        _method(factory, 2)(factory)
    return result


def utilization(rows, luid):
    engines = {}
    for name, value in rows:
        name = name.lower()
        if luid not in name:
            continue
        match = re.search(r"_phys_(\d+)_eng_(\d+)_", name)
        if match:
            key = match.groups()
            engines[key] = engines.get(key, 0.0) + max(0.0, value)
    if engines:
        return round(min(100., max(engines.values())), 1)
    return None


class WindowsGPU:
    def __init__(self):
        self.query = PTR()
        self.name = None
        try:
            devices = adapters()
            if not devices:
                return
            self.total, self.name, self.tag = max(devices, key=lambda d: d[0])
            self.pdh = c.WinDLL("pdh.dll", winmode=0x800)
            if self.pdh.PdhOpenQueryW(None, 0, c.byref(self.query)):
                self.query = PTR()
                return
            self.engine = self._add(r"\GPU Engine(*)\Utilization Percentage")
            self.memory = self._add(r"\GPU Adapter Memory(*)\Dedicated Usage")
            self.pdh.PdhCollectQueryData(self.query)
        except (OSError, AttributeError, ValueError):
            self.close()

    def _add(self, path):
        handle = PTR()
        if not self.pdh.PdhAddEnglishCounterW(self.query, path, 0, c.byref(handle)):
            return handle
        return None

    def _rows(self, counter):
        if not counter:
            return []
        fn = self.pdh.PdhGetFormattedCounterArrayW
        size, count = UINT(), UINT()
        rc = fn(counter, 0x200, c.byref(size), c.byref(count), None)
        if (rc & 0xffffffff) != MORE_DATA or not (0 < size.value <= 16*1024*1024):
            return []
        buf = c.create_string_buffer(size.value)
        if fn(counter, 0x200, c.byref(size), c.byref(count), buf):
            return []  # process list changed between calls, retry next tick
        array = c.cast(buf, c.POINTER(Item))
        return [(array[i].name, array[i].value.number) for i in range(count.value)
                if array[i].value.status in (0, 1) and array[i].name]

    def read(self):
        if not self.name:
            return None
        used = load = None
        if self.query and not self.pdh.PdhCollectQueryData(self.query):
            load = utilization(self._rows(self.engine), self.tag)
            if self.total:
                used = next((round(n/1048576) for k, n in self._rows(self.memory)
                             if self.tag in k.lower()), None)
        return dict(ok=True, source="windows-wddm", name=self.name, usage=load,
                    vram_total_mb=round(self.total/1048576) or None, vram_used_mb=used,
                    power=None, clock=None, mem_clock=None, temp=None, fan=None)

    def close(self):
        if self.query:
            self.pdh.PdhCloseQuery(self.query)
            self.query = PTR()
