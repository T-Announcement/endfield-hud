"""Reproducible acceptance checks for the Endfield HUD.

Run with:  .venv\\Scripts\\python.exe tools\\verify_all.py
"""
from __future__ import annotations

import http.client
import json
import math
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.audio import AudioAnalyzer  # noqa: E402
from app.config import load_config  # noqa: E402
from app.display import browser_args, pick_screen  # noqa: E402
from app.mahm import Mahm  # noqa: E402
from app.network import NetworkMonitor  # noqa: E402
from app.sensors import SensorBridge  # noqa: E402

RESULTS: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("PASS" if ok else "FAIL") + f"  {name}" + (f"  — {detail}" if detail else ""))
    return ok


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_health(port: int, timeout: float = 25.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as response:
                if response.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.25)
    return False


def get_json(port: int, path: str) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def test_sensor_source() -> None:
    bridge = SensorBridge().read()
    cpu = bridge.get("cpu") or {}
    gpu = bridge.get("gpu") or {}
    check("AC1 传感器桥在线", bool(bridge.get("ok")), bridge.get("reason", ""))
    check("AC1 传感器桥 CPU 温度", cpu.get("temp") is not None, f"temp={cpu.get('temp')}")
    check("AC1 传感器桥 GPU 温度/显存",
          gpu.get("temp") is not None and bool(gpu.get("vram_total_mb")),
          f"temp={gpu.get('temp')} vram={gpu.get('vram_used_mb')}/{gpu.get('vram_total_mb')}")


def test_audio_dsp(cfg: dict) -> None:
    bands_count = int(cfg.get("audio", {}).get("bands", 56))
    analyzer = AudioAnalyzer({"audio": {"enabled": False, "bands": bands_count, "wave_points": 64, "samplerate": 48000}})
    sr = 48000
    t = np.arange(2048) / sr
    tone = (0.25 * np.sin(2 * math.pi * 440 * t)).astype(np.float32).reshape(-1, 1)
    for _ in range(30):
        analyzer._process(tone)  # noqa: SLF001 - deliberate DSP-level check
    snap = analyzer.snapshot()
    peak = max(range(len(snap["bands"])), key=lambda i: snap["bands"][i])
    center = analyzer.band_centers()[peak]
    check("AC4 440Hz 峰值频段 400–470Hz", 400 <= center <= 470, f"band {peak} center={center:.1f}Hz value={snap['bands'][peak]:.2f}")
    check("AC4 测试音频段能量 > 0.5", snap["bands"][peak] > 0.5, f"{snap['bands'][peak]:.2f}")

    silence = np.zeros((2048, 1), dtype=np.float32)
    for _ in range(80):
        analyzer._process(silence)  # noqa: SLF001
    quiet = max(analyzer.snapshot()["bands"])
    check("AC4 静音回落 < 0.05", quiet < 0.05, f"max={quiet:.3f}")


def test_layout_plan() -> None:
    cfg = load_config()
    screen = pick_screen(cfg.get("display", {}).get("mode", "secondary"))
    check("AC6 自动选择副屏", not screen["primary"], str(screen["device"]))
    left, top, right, bottom = screen["bounds"]
    check("AC6 副屏几何 2560,0 1680×1050", (left, top, right - left, bottom - top) == (2560, 0, 1680, 1050),
          f"{left},{top} {right - left}×{bottom - top}")
    args, profile = browser_args(cfg, 8765, screen)
    check("AC6 启动参数含副屏位置", "--window-position=2560,0" in args and "--window-size=1680,1050" in args)
    check("AC6 浏览器 profile 独立", "browser" in str(profile), str(profile))


def test_network_offline() -> None:
    monitor = NetworkMonitor()
    monitor._ssid = "RUC-Mobile"  # noqa: SLF001 - simulate stale cached Wi-Fi name
    monitor._ping_ms = 8.0  # noqa: SLF001
    original = socket.create_connection

    def offline(*args, **kwargs):
        raise OSError("offline regression test")

    socket.create_connection = offline
    try:
        monitor._measure_latency()  # noqa: SLF001
        snap = monitor.snapshot()
    finally:
        socket.create_connection = original
    check("AC7 断网时不再用旧 SSID 判 ONLINE",
          snap["online"] is False and snap["ping_ms"] is None and snap["ok"] is False,
          f"online={snap['online']} ping={snap['ping_ms']}")


def test_server() -> None:
    port = free_port()
    log_path = ROOT / "work" / "verify_server.log"
    log = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "app.server", "--port", str(port)],
        cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT, text=True,
    )
    try:
        check("AC2 服务启动", wait_health(port, 25), f"port={port}")
        snapshot = get_json(port, "/api/snapshot")
        system = snapshot.get("system", {})
        cpu = system.get("cpu", {})
        gpu = system.get("gpu", {})
        ram = system.get("ram", {})
        check("AC2 /api/snapshot 结构", all(key in snapshot for key in ("system", "weather", "audio", "server")))
        check("AC1 CPU 字段", isinstance(cpu.get("usage"), (int, float)) and cpu.get("temp") is not None,
              f"usage={cpu.get('usage')} temp={cpu.get('temp')}")
        check("AC1 GPU 字段", gpu.get("ok") and gpu.get("name") and gpu.get("vram_total_mb"),
              f"{gpu.get('name')} {gpu.get('vram_used_mb')}/{gpu.get('vram_total_mb')}MB")
        check("AC1 内存字段", ram.get("total_mb", 0) > 0, f"{ram.get('used_mb')}/{ram.get('total_mb')}MB")
        check("AC1 帧率字段存在", "ok" in system.get("fps", {}), str(system.get("fps")))

        # weather may still be resolving the first request
        deadline = time.time() + 35
        weather = snapshot.get("weather", {})
        while time.time() < deadline:
            weather = get_json(port, "/api/snapshot").get("weather", {})
            if weather.get("temp") is not None and not weather.get("stale"):
                break
            time.sleep(2)
        check("AC5 天气实时数据", weather.get("temp") is not None, f"{weather.get('text')} {weather.get('temp')}°C")
        check("AC5 天气非缓存", not weather.get("stale"), weather.get("error") or "fresh")
        check("AC5 中文天气/城市", "北京" in str(weather.get("city", "")), str(weather.get("city")))

        # static page
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10) as response:
            html = response.read().decode("utf-8")
        for marker in ("ENDFIELD", "audio-canvas", "cpu-gauge", "cpu-chart", "fps-value"):
            check(f"AC2 页面包含 {marker}", marker in html)

        # SSE for six seconds
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("GET", "/stream")
        response = conn.getresponse()
        deadline = time.time() + 6
        frames = 0
        init_seen = False
        last_frame = None
        while time.time() < deadline:
            line = response.readline()
            if not line:
                break
            text = line.decode("utf-8", "replace").strip()
            if text == "event: init":
                init_seen = True
            elif text.startswith("data: "):
                try:
                    payload = json.loads(text[6:])
                except json.JSONDecodeError:
                    continue
                if init_seen and "history" in payload:
                    check("AC2 SSE 历史数据", isinstance(payload["history"], list), f"{len(payload['history'])} rows")
                    init_seen = False
                    continue
                frames += 1
                last_frame = payload
        response.close()
        conn.close()
        check("AC2 SSE 6 秒 ≥ 50 帧（10Hz）", frames >= 50, f"{frames} frames")
        if last_frame:
            bands = last_frame.get("audio", {}).get("bands", [])
            expected = int(load_config().get("audio", {}).get("bands", 56))
            check(f"AC2 每帧 {expected} 段音频", len(bands) == expected, f"{len(bands)} bands")
            check("AC2 每帧含系统数据", "cpu" in (last_frame.get("system") or {}))
        check("AC4 服务端 loopback 在线", last_frame.get("audio", {}).get("ok") if last_frame else False,
              last_frame.get("audio", {}).get("device", "") if last_frame else "")
    finally:
        # The venv python.exe is a launcher; /T also stops the real interpreter child.
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                       capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()


def main() -> int:
    print("Endfield HUD acceptance checks")
    print(f"python: {sys.executable}")
    print("-" * 78)
    test_layout_plan()
    test_audio_dsp(load_config())
    test_network_offline()
    test_sensor_source()
    test_server()
    failed = [item for item in RESULTS if not item["ok"]]
    summary = {"ok": not failed, "passed": len(RESULTS) - len(failed), "failed": len(failed), "results": RESULTS}
    (ROOT / "work" / "verify_result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("-" * 78)
    print(f"{summary['passed']} passed, {summary['failed']} failed")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
