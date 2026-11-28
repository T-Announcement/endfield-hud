"""Aggregate all telemetry into one JSON snapshot per second."""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import time
import winreg
from pathlib import Path

import psutil

from .config import CONFIG_PATH
from .audio import AudioAnalyzer
from .mahm import Mahm
from .network import NetworkMonitor
from .rtss import Rtss
from .sensors import SensorBridge
from .weather import Weather
from . import wininfo

CREATE_NO_WINDOW = 0x08000000


def _cpu_name() -> str:
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
        return str(value).strip()
    except Exception:
        return platform.processor() or "CPU"


class NvidiaSmi:
    """Fallback for machines where MSI Afterburner is not running."""

    FIELDS = "name,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,clocks.current.graphics,clocks.current.memory,fan.speed"

    def __init__(self):
        self.exe = shutil.which("nvidia-smi")
        self.last = 0.0
        self.cache: dict | None = None

    @property
    def available(self) -> bool:
        return bool(self.exe)

    def static_info(self) -> tuple[str | None, int | None]:
        if not self.exe:
            return None, None
        try:
            out = subprocess.check_output(
                [self.exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                timeout=3, creationflags=CREATE_NO_WINDOW,
            ).decode("utf-8", "replace").splitlines()
            if out:
                parts = [p.strip() for p in out[0].split(",")]
                return parts[0], int(float(parts[1])) if len(parts) > 1 else None
        except Exception:
            pass
        return None, None

    def read(self) -> dict | None:
        if not self.exe:
            return None
        now = time.time()
        if self.cache is not None and now - self.last < 1.2:
            return self.cache
        try:
            out = subprocess.check_output(
                [self.exe, "--query-gpu=" + self.FIELDS, "--format=csv,noheader,nounits"],
                timeout=2.5, creationflags=CREATE_NO_WINDOW,
            ).decode("utf-8", "replace").splitlines()
            if not out:
                return None
            parts = [p.strip() for p in out[0].split(",")]

            def num(index: int):
                try:
                    return float(parts[index])
                except Exception:
                    return None

            result = {
                "name": parts[0],
                "temp": num(1),
                "usage": num(2),
                "vram_used_mb": num(3),
                "vram_total_mb": num(4),
                "power": num(5),
                "clock": num(6),
                "mem_clock": num(7),
                "fan": num(8),
            }
            self.cache = result
            self.last = now
            return result
        except Exception:
            return None


class Collector:
    def __init__(self, cfg: dict, start_audio: bool = True):
        self.cfg = cfg
        self.mahm = Mahm()
        self.rtss = Rtss(cfg.get("fps_ignore", []))
        self.sensors = SensorBridge()
        self.nvidia = NvidiaSmi()
        self.nv_name, self.nv_total = self.nvidia.static_info()
        self.cpu_name = _cpu_name()
        self.started = time.time()
        ab_cfg = cfg.get("afterburner", {})
        self.rtss_exe = Path(ab_cfg.get("rtss_dir") or "") / "RTSS.exe"
        self.fps_ignore = {str(x).lower() for x in cfg.get("fps_ignore", [])}
        self.auto_start_rtss = bool(cfg.get("fps", {}).get("auto_start_rtss", True))
        self.fps_screen = (cfg.get("fps") or {}).get("screen", "primary")
        self._last_rtss_try = 0.0
        self._rtss_checked = 0.0
        self._rtss_cache = False
        self._disks_at = 0.0
        self._disks_cache: list[dict] = []
        self._proc_count_at = 0.0
        self._proc_count = 0
        if self.auto_start_rtss and not self._rtss_running():
            self._start_rtss()
        self.weather = Weather(cfg.get("weather", {}), Path(__file__).resolve().parent.parent / "work")
        self.weather.start()
        self.audio = AudioAnalyzer(cfg)
        if start_audio:
            self.audio.start()
        self.network = NetworkMonitor()
        self.network.start()
        psutil.cpu_percent(percpu=True)  # prime the counters

    def close(self) -> None:
        self.weather.stop()
        self.audio.stop()
        self.network.stop()

    def collect(self) -> dict:
        cores = [round(v, 1) for v in psutil.cpu_percent(percpu=True)]
        cpu_usage = round(sum(cores) / len(cores), 1) if cores else 0.0
        memory = psutil.virtual_memory()
        ram = {
            "used_mb": round(memory.used / 1048576, 0),
            "total_mb": round(memory.total / 1048576, 0),
            "percent": round(memory.percent, 1),
        }
        try:
            battery = psutil.sensors_battery()
        except Exception:
            battery = None
        power = {
            "percent": round(battery.percent, 0) if battery else None,
            "plugged": bool(battery.power_plugged) if battery else None,
        }

        mahm = self.mahm.read()
        sensor = self.sensors.read()
        gpu = self._gpu_from_sensor(sensor)
        if gpu is None:
            gpu = self._gpu_from_nvidia()
        if not gpu.get("ok"):
            fallback = self._gpu_from_mahm(mahm) if mahm["ok"] else None
            if fallback is not None:
                gpu = fallback

        cpu = {
            "name": self.cpu_name,
            "logical": psutil.cpu_count(logical=True) or len(cores),
            "physical": psutil.cpu_count(logical=False) or 0,
            "usage": cpu_usage,
            "cores": cores,
            "temp": None,
            "temp_max": None,
            "power": None,
            "clock": None,
        }
        cpu_temp_source = None
        if sensor.get("ok"):
            sc = sensor.get("cpu") or {}
            if sc.get("name"):
                cpu["name"] = str(sc["name"])
            if sc.get("temp") is not None:
                cpu["temp"] = round(float(sc["temp"]), 1)
                cpu_temp_source = "sensor"
            if sc.get("temp_max") is not None:
                cpu["temp_max"] = round(float(sc["temp_max"]), 1)
            if sc.get("power") is not None and float(sc["power"]) > 0:
                cpu["power"] = round(float(sc["power"]), 1)
            if sc.get("clock") is not None and float(sc["clock"]) > 0:
                cpu["clock"] = round(float(sc["clock"]), 0)

        if cpu["temp"] is None and mahm["ok"]:
            entries = mahm["entries"]
            cpu["temp"] = self._value(entries, name="CPU temperature", src_id=0x80, global_only=True)
            temps = [e["value"] for e in entries if e["id"] == 0x80 and e["gpu"] is not None and e["value"] is not None]
            if cpu["temp"] is not None:
                temps.append(cpu["temp"])
            cpu["temp_max"] = round(max(temps), 1) if temps else cpu["temp"]
            if cpu["temp"] is not None:
                cpu_temp_source = "mahm"
        if cpu["temp_max"] is None and cpu["temp"] is not None:
            cpu["temp_max"] = cpu["temp"]
        if cpu["power"] is None and mahm["ok"]:
            cpu["power"] = self._value(mahm["entries"], name="CPU power", src_id=0x100)
        if cpu["clock"] is None and mahm["ok"]:
            cpu["clock"] = self._value(mahm["entries"], name="CPU clock", src_id=0xA0, global_only=True)
        if cpu["clock"] is None:
            # Universal fallback: Windows exposes the current logical CPU
            # frequency even when the elevated sensor bridge is unavailable.
            try:
                freq = psutil.cpu_freq()
                if freq and freq.current and freq.current > 0:
                    cpu["clock"] = round(freq.current, 0)
            except Exception:
                pass

        cpu["power_estimated"] = False
        if cpu["power"] is None:
            # Last-resort system estimate. It is marked EST in the UI and
            # must never be presented as a measured package power.
            try:
                tdp_w = float((self.cfg.get("power") or {}).get("cpu_tdp_w", 45.0))
                cpu["power"] = round(max(1.5, float(cpu["usage"]) / 100.0 * tdp_w), 1)
                cpu["power_estimated"] = True
            except Exception:
                pass

        monitors = wininfo.list_monitors()
        selected_index = wininfo.screen_index(self.fps_screen)
        selected_info = wininfo.screen_info(selected_index)
        selected_pids = wininfo.pids_on_monitor(selected_index)
        rtss_running = self._rtss_running()
        if not rtss_running and self.auto_start_rtss:
            self._ensure_rtss(selected_pids)
            rtss_running = self._rtss_running()
        if not rtss_running and self.auto_start_rtss and time.time() - self._last_rtss_try > 30:
            # Keep the FPS provider alive between games; starting it after the
            # game has already hooked can leave the panel on REFRESH RATE.
            self._last_rtss_try = time.time()
            self._start_rtss()
            rtss_running = self._rtss_running()
        if rtss_running:
            fps = self.rtss.read(selected_pids)
        else:
            fps = {"ok": False, "reason": "RTSS is not running", "primary": True}
        rtss_mapping = rtss_running and fps.get("reason") != "RTSS shared memory not found"
        if not fps["ok"] and mahm["ok"] and selected_pids:
            entry = self.mahm.find(mahm["entries"], name="Framerate", src_id=0x50)
            if entry and entry["value"]:
                fps = {
                    "ok": True, "fps": round(entry["value"], 1),
                    "frame_ms": round(1000.0 / entry["value"], 2) if entry["value"] else None,
                    "app": "3D APPLICATION", "pid": None, "source": "MSI Afterburner",
                }

        total_power = None
        total_power_source = None
        battery_power = sensor.get("battery_power_w") if sensor.get("ok") else None
        if battery_power is not None and float(battery_power) > 0:
            total_power = round(float(battery_power), 1)
            total_power_source = "battery"
        elif cpu.get("power") is not None and gpu and gpu.get("power") is not None:
            # Windows has no universal wall-power sensor on AC. This is a
            # full-system estimate: CPU + GPU + RAM + storage + display + fans
            # + VRM/platform overhead. It is labeled EST in the UI; it is not
            # presented as a measured wall power.
            cpu_gpu = float(cpu["power"]) + float(gpu["power"])
            ram_gb = float(ram.get("total_mb") or 0) / 1024.0
            platform_w = 12.0 + ram_gb * 0.35 + 8.0
            total_power = round(cpu_gpu + platform_w, 1)
            total_power_source = "estimate"

        now = time.time()
        if now - self._proc_count_at > 5:
            self._proc_count = len(psutil.pids())
            self._proc_count_at = now
        return {
            "ts": round(time.time(), 3),
            "os": f"{platform.system()} {platform.release()}",
            "display": {
                "primary": wininfo.primary_display(),
                "monitors": monitors,
                "selected": selected_index,
                "selected_info": selected_info,
            },
            "fps_screen": selected_index,
            "network": self.network.snapshot(),
            "cpu": cpu,
            "gpu": gpu,
            "ram": ram,
            "disks": self._disks(),
            "power": power,
            "total_power": total_power,
            "total_power_source": total_power_source,
            "fps": fps,
            "uptime_s": int(time.time() - psutil.boot_time()),
            "boot_time": round(psutil.boot_time(), 0),
            "proc_count": self._proc_count,
            "sources": {
                "sensor": bool(sensor.get("ok")),
                "sensor_cpu": cpu_temp_source == "sensor",
                "sensor_age": sensor.get("age"),
                "cpu_temp_source": cpu_temp_source,
                "mahm": bool(mahm["ok"]),
                "rtss": bool(rtss_mapping),
                "fps_active": bool(fps.get("ok")),
                "nvidia_smi": self.nvidia.available,
                "mahm_reason": None if mahm["ok"] else mahm.get("reason"),
            },
        }

    def _disks(self) -> list[dict]:
        now = time.time()
        if now - self._disks_at < 5:
            return self._disks_cache
        out = []
        seen = set()
        try:
            parts = psutil.disk_partitions(all=False)
        except Exception:
            return out
        for part in parts:
            mount = part.mountpoint
            if not mount or mount in seen:
                continue
            opts = (part.opts or "").lower()
            fstype = (part.fstype or "").lower()
            if "cdrom" in opts or fstype in ("", "cdrom"):
                continue
            try:
                usage = psutil.disk_usage(mount)
            except Exception:
                continue
            if usage.total <= 0:
                continue
            seen.add(mount)
            device = part.device or mount
            label = device.rstrip("\\") if platform.system() == "Windows" else mount
            out.append({
                "device": device,
                "label": label,
                "mount": mount,
                "total_gb": round(usage.total / (1024 ** 3), 1),
                "used_gb": round(usage.used / (1024 ** 3), 1),
                "percent": round(usage.percent, 1),
            })
        out.sort(key=lambda d: d["mount"].lower())
        self._disks_cache = out
        self._disks_at = now
        return out

    def set_fps_screen(self, value: str | int) -> int:
        index = wininfo.screen_index(value)
        self.fps_screen = index
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {}
            data.setdefault("fps", {})["screen"] = index
            CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
            tmp = CONFIG_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(CONFIG_PATH)
        except Exception:
            pass
        return index

    def _rtss_running(self) -> bool:
        now = time.time()
        if now - self._rtss_checked < 2.0:
            return self._rtss_cache
        self._rtss_checked = now
        self._rtss_cache = False
        try:
            for proc in psutil.process_iter(["name"]):
                if (proc.info.get("name") or "").lower() == "rtss.exe":
                    self._rtss_cache = True
                    break
        except Exception:
            pass
        return self._rtss_cache

    def _ensure_rtss(self, selected_pids: set[int]) -> None:
        now = time.time()
        if now - self._last_rtss_try < 10 or not self.rtss_exe.exists():
            return
        candidates = set(self.fps_ignore) | {
            "python.exe", "pythonw.exe", "deepseek harness.exe",
            "wechat.exe", "weixin.exe", "textinputhost.exe",
        }
        has_primary_app = False
        for pid in selected_pids:
            try:
                name = (psutil.Process(pid).name() or "").lower()
            except Exception:
                continue
            if name and name not in candidates:
                has_primary_app = True
                break
        if not has_primary_app:
            return
        self._last_rtss_try = now
        self._start_rtss()

    def _start_rtss(self) -> None:
        if not self.rtss_exe.exists():
            return
        try:
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 6
            subprocess.Popen([str(self.rtss_exe)], cwd=str(self.rtss_exe.parent),
                             startupinfo=startup, close_fds=True)
        except Exception:
            pass

    @staticmethod
    def _gpu_from_sensor(sensor: dict) -> dict | None:
        if not sensor.get("ok"):
            return None
        info = sensor.get("gpu") or {}
        if not info:
            return None
        if info.get("temp") is None and info.get("usage") is None:
            return None
        total = info.get("vram_total_mb")
        used = info.get("vram_used_mb")

        def rounded(value, digits=1):
            try:
                return round(float(value), digits)
            except Exception:
                return None

        return {
            "ok": True,
            "name": info.get("name") or "NVIDIA GPU",
            "driver": None,
            "usage": rounded(info.get("usage")),
            "temp": rounded(info.get("temp")),
            "hotspot": rounded(info.get("hotspot")),
            "vram_used_mb": rounded(used, 0),
            "vram_total_mb": rounded(total, 0),
            "power": rounded(info.get("power")),
            "clock": rounded(info.get("clock"), 0),
            "mem_clock": rounded(info.get("mem_clock"), 0),
            "fan": None,
            "source": "LibreHardwareMonitor",
        }

    @staticmethod
    def _value(entries: list[dict], name: str | None = None, src_id: int | None = None,
               global_only: bool = False):
        entry = Mahm.find(entries, name=name, src_id=src_id, global_only=global_only)
        if entry is None or entry["value"] is None:
            return None
        return round(entry["value"], 3)

    def _gpu_prefix(self, entries: list[dict]) -> str:
        prefix = str(self.cfg.get("afterburner", {}).get("gpu_prefix") or "GPU1")
        if any(e["name"].startswith(prefix + " ") for e in entries):
            return prefix
        for entry in entries:
            if entry["name"].endswith(" usage") and not entry["name"].startswith("CPU"):
                return entry["name"][:-len(" usage")]
        return prefix

    def _gpu_from_mahm(self, mahm: dict) -> dict | None:
        entries = mahm["entries"]
        prefix = self._gpu_prefix(entries)
        memory = Mahm.find(entries, name=f"{prefix} memory usage")
        if memory is None:
            return None
        total = int(memory["max"] or 0)
        if total <= 0:
            total = int(self.nv_total or 0)
        if total <= 0:
            total = 8192
        device = self.nv_name
        driver = None
        match = str(self.cfg.get("afterburner", {}).get("gpu_match") or "NVIDIA").upper()
        for gpu in mahm["gpus"]:
            if match in (gpu.get("device") or "").upper():
                device = gpu["device"]
                driver = gpu.get("driver") or None
                break
        else:
            if mahm["gpus"]:
                device = mahm["gpus"][0].get("device") or device
                driver = mahm["gpus"][0].get("driver") or None
        if not device:
            device = "GPU"
        fan = self._value(entries, name=f"{prefix} fan speed", src_id=0x10)
        return {
            "ok": True,
            "name": device,
            "driver": driver,
            "usage": self._value(entries, name=f"{prefix} usage", src_id=0x30),
            "temp": self._value(entries, name=f"{prefix} temperature", src_id=0x00),
            "vram_used_mb": round(memory["value"] or 0, 0),
            "vram_total_mb": total,
            "power": self._value(entries, name=f"{prefix} power", src_id=0x61),
            "clock": self._value(entries, name=f"{prefix} core clock", src_id=0x20),
            "mem_clock": self._value(entries, name=f"{prefix} memory clock", src_id=0x22),
            "fan": fan,
            "source": "MSI Afterburner",
        }

    def _gpu_from_nvidia(self) -> dict | None:
        info = self.nvidia.read()
        if not info:
            return {
                "ok": False, "name": self.nv_name or "GPU", "driver": None, "usage": None, "temp": None,
                "vram_used_mb": None, "vram_total_mb": self.nv_total, "power": None,
                "clock": None, "mem_clock": None, "fan": None, "source": "none",
            }
        info = dict(info)
        info["ok"] = True
        info["driver"] = None
        info["source"] = "nvidia-smi"
        return info


def main() -> None:
    parser = argparse.ArgumentParser(description="One-shot telemetry dump")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    from .config import load_config

    cfg = load_config(args.config)
    collector = Collector(cfg, start_audio=False)
    try:
        time.sleep(0.3)
        print(json.dumps(collector.collect(), ensure_ascii=False, indent=2))
    finally:
        collector.close()


if __name__ == "__main__":
    main()
