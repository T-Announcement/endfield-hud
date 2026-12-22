"""Read the optional, elevated sensor bridge JSON written by tools/sensorbridge.

The bridge is deliberately a separate process because reading Intel CPU
package temperature/power needs MSR access (a kernel driver) and therefore
administrator rights.  The HUD itself stays unprivileged: it only reads the
JSON file that the task writes under ProgramData.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL_DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "EndfieldHUD" / "sensors.json"
PROGRAM_DATA = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "EndfieldHUD" / "sensors.json"
DEV_PATH = ROOT / "work" / "sensors.json"


class SensorBridge:
    def __init__(self) -> None:
        self.paths = [PROGRAM_DATA, LOCAL_DATA, DEV_PATH]
        self.last_path: Path | None = None
        self.last_error = "sensor bridge file not found"

    def read(self) -> dict:
        now = time.time()
        best: dict | None = None
        best_age = 999.0
        for path in self.paths:
            try:
                stat = path.stat()
            except OSError:
                continue
            age = now - stat.st_mtime
            if not -1 <= age <= 6.0 or stat.st_size > 65536:
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(data, dict) or "cpu" not in data:
                continue
            if age < best_age:
                best = data
                best_age = age
                self.last_path = path
        if best is None:
            return {"ok": False, "age": None, "reason": self.last_error}
        def number(v):
            return v if type(v) in (int, float) and -1e9 < v < 1e9 and math.isfinite(v) else None

        def readings(key):
            row = best.get(key)
            if not isinstance(row, dict):
                return {}
            return {k: v[:256] if k == "name" and isinstance(v, str) else number(v)
                    for k, v in row.items()}
        cpu = readings("cpu")
        gpu = readings("gpu")
        cpu_ok = cpu.get("temp") is not None or (cpu.get("power") or 0) > 0
        return {
            "ok": True,
            "age": round(best_age, 2),
            "cpu": cpu,
            "gpu": gpu,
            "cpu_ok": bool(cpu_ok),
            "battery_power_w": number(best.get("battery_power_w")),
        }
