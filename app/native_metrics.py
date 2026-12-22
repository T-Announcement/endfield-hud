"""In-process hardware readings. Unsupported drivers fall back to existing sources."""
import ctypes as c


class Value(c.Structure):
    _fields_ = [("status",c.c_uint),("value",c.c_double)]

class Memory(c.Structure):
    _fields_ = [(k,c.c_ulonglong) for k in ("total","free","used")]

class Util(c.Structure):
    _fields_ = [("gpu",c.c_uint),("memory",c.c_uint)]

class Native:
    def __init__(self):
        self.query = c.c_void_p()
        self.counter = c.c_void_p()
        self.nv = None
        self.device = c.c_void_p()
        self.name = None
        try:
            self.pdh = c.WinDLL("pdh.dll", winmode=0x800)
            if not self.pdh.PdhOpenQueryW(None, 0, c.byref(self.query)):
                path = r"\Energy Meter(RAPL_Package0_PKG)\Power"
                if not self.pdh.PdhAddEnglishCounterW(self.query,path,0,c.byref(self.counter)):
                    self.pdh.PdhCollectQueryData(self.query)
        except (OSError,AttributeError):
            self.counter = c.c_void_p()
        try:
            nv = c.CDLL("nvml.dll",winmode=0x800)
            if nv.nvmlInit_v2() == 0:
                self.nv = nv
                if not nv.nvmlDeviceGetHandleByIndex_v2(0,c.byref(self.device)):
                    buf = c.create_string_buffer(128)
                    if not nv.nvmlDeviceGetName(self.device,buf,len(buf)):
                        self.name = buf.value.decode(errors="replace")
        except (OSError,AttributeError):
            self.name = None

    def watts(self):
        if not self.counter or self.pdh.PdhCollectQueryData(self.query):
            return None
        v = Value()
        if not self.pdh.PdhGetFormattedCounterValue(self.counter,0x200,None,c.byref(v)):
            if v.status in (0,1) and 0 < v.value < 2000000:
                return round(v.value/1000,1)
        return None

    def gpu(self):
        if not self.name:
            return None
        def get(method,*args,kind=c.c_uint):
            result = kind()
            fn = getattr(self.nv,"nvmlDeviceGet"+method,None)
            if fn and not fn(self.device,*args,c.byref(result)):
                return result.value if kind is c.c_uint else result
        mem = get("MemoryInfo",kind=Memory)
        util = get("UtilizationRates",kind=Util)
        if mem is None or util is None:
            return None
        mw = get("PowerUsage")
        return dict(name=self.name,usage=util.gpu,temp=get("Temperature",0),
                    vram_used_mb=mem.used//1048576,vram_total_mb=mem.total//1048576,
                    power=round(mw/1000,2) if mw else None,clock=get("ClockInfo",0),
                    mem_clock=get("ClockInfo",2),fan=get("FanSpeed"),source="nvml")

    def close(self):
        if self.query:
            self.pdh.PdhCloseQuery(self.query)
            self.query = None
        if self.nv:
            self.nv.nvmlShutdown()
            self.nv = None
