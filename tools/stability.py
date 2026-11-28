"""Sample the HUD server's memory and health for N seconds (stability gate)."""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
pid = int(sys.argv[1])
duration = int(sys.argv[2]) if len(sys.argv) > 2 else 600
interval = int(sys.argv[3]) if len(sys.argv) > 3 else 10
port = int(sys.argv[4]) if len(sys.argv) > 4 else 8765

# Prefer the PID reported by the HTTP process itself (venv python.exe is a launcher shim).
try:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as response:
        reported = json.loads(response.read().decode("utf-8")).get("pid")
        if reported:
            pid = int(reported)
except Exception:
    pass

proc = psutil.Process(pid)
proc.cpu_percent(None)
samples = []
start = time.time()
failures = 0
while time.time() - start < duration:
    try:
        rss = proc.memory_info().rss
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as response:
            ok = response.status == 200
        if not ok:
            failures += 1
    except Exception:
        failures += 1
        rss = proc.memory_info().rss if proc.is_running() else 0
    samples.append({
        "t": round(time.time() - start, 1),
        "rss_mb": round(rss / 1048576, 1),
        "cpu": round(proc.cpu_percent(None), 1),
        "alive": proc.is_running(),
    })
    time.sleep(interval)

end_rss = samples[-1]["rss_mb"] if samples else 0
start_rss = samples[0]["rss_mb"] if samples else 0
result = {
    "pid": pid,
    "duration_s": round(time.time() - start, 1),
    "samples": samples,
    "start_rss_mb": start_rss,
    "end_rss_mb": end_rss,
    "growth_mb": round(end_rss - start_rss, 1),
    "api_failures": failures,
    "alive": proc.is_running(),
    "ok": proc.is_running() and failures == 0 and (end_rss - start_rss) < 80,
}
out = ROOT / "work" / "stability.json"
out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: result[k] for k in ("pid", "duration_s", "start_rss_mb", "end_rss_mb", "growth_mb", "api_failures", "alive", "ok")}, ensure_ascii=False))
