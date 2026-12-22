"""Repeatable tests on Windows. No external services, drivers or personal files."""
import copy
import http.client
import json
import os
import socket
import tempfile
import threading
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch, Mock

import numpy as np
from app import __version__, browser, config, deps, display, metrics, panel, server, wddm, wininfo
from app.audio import AudioAnalyzer
from app.sensors import SensorBridge
from app.weather import Weather


class CleanDirectory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "全新 用户"
        self.root.mkdir()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        for obj, name, path in [(config, "WORK_DIR", self.root / "work"),
                                (config, "CONFIG_PATH", self.root / "config.json"),
                                (metrics, "CONFIG_PATH", self.root / "config.json"),
                                (metrics, "WORK_DIR", self.root / "work"),
                                (server, "DATA_DIR", self.root)]:
            self.stack.enter_context(patch.object(obj, name, path))


class Configuration(CleanDirectory):
    def test_public_defaults(self):
        self.assertEqual(config.load_config(), config.DEFAULTS | {
            "power": {"total_estimate": False}, "ui": {"show_power": True}})
        for f in ["config.json", "config-public.json"]:
            self.assertEqual(json.loads((config.ROOT / f).read_text(encoding="utf8")), config.DEFAULTS)
        saved = json.loads(config.CONFIG_PATH.read_text(encoding="utf8"))
        self.assertFalse(saved["weather"]["city"])
        self.assertIsNone(saved["weather"]["latitude"])
        self.assertFalse(saved["fps"]["auto_start_rtss"])

    def test_protected_directory(self):
        blocked = self.root / "unwritable"
        blocked.touch()
        with patch.dict(os.environ, {"LOCALAPPDATA": str(self.root)}):
            self.assertEqual(config._writable_base(blocked), self.root / "EndfieldHUD")

    def test_old_or_broken_config(self):
        config.CONFIG_PATH.write_text("{", encoding="utf8")
        with self.assertLogs("endfield.config", level="WARNING") as messages:
            self.assertEqual(config.load_config()["port"], 8765)
        self.assertNotIn(str(self.root), messages.output[0])
        messages.output[0].encode("ascii")
        config.CONFIG_PATH.write_text(json.dumps({
            "audio": {"bands": -9}, "display": None, "weather": 1,
            "host": "0.0.0.0", "fps_ignore": [None, "explorer.exe"], "port": 100000,
            "afterburner": {"auto_start": True}, "fps": {"auto_start_rtss": True}
        }), encoding="utf-8-sig")
        cfg = config.load_config()
        self.assertEqual((cfg["host"], cfg["port"]), ("127.0.0.1", 8765))
        self.assertEqual(cfg["audio"]["bands"], 56)
        self.assertEqual(cfg["fps_ignore"], ["explorer.exe"])
        self.assertFalse(cfg["afterburner"]["auto_start"])
        self.assertFalse(cfg["fps"]["auto_start_rtss"])

    def test_missing_optional_runtimes(self):
        with patch.object(deps, "mapping_exists", return_value=False):
            self.assertEqual(deps.ensure_sources({}), {"rtss": False, "mahm": False})

    def test_disabled_weather_ignores_old_files(self):
        (self.root / "weather_cache.json").write_text('{"temp": 12}')
        service = Weather({"enabled": False}, self.root)
        service.start()
        self.assertTrue(service.get()["disabled"])
        self.assertIsNone(service._thread)

    def test_optional_sensor_data(self):
        bridge = SensorBridge()
        f = self.root / "sensors.json"
        bridge.paths = [f]
        self.assertFalse(bridge.read()["ok"])
        f.write_text('{"cpu":{"temp":"err","power":44.1},"gpu":[],"battery_power_w":55.5}')
        self.assertIsNone(bridge.read()["cpu"]["temp"])
        self.assertEqual(bridge.read()["battery_power_w"], 55.5)
        os.utime(f, (1, 1))
        self.assertFalse(bridge.read()["ok"])


class Screens(unittest.TestCase):
    def test_scaling(self):
        for w,h,dpi in [(1280,720,1), (1366,768,1.5), (1680,1050,1.5),
                        (1920,1080,1.25), (2560,1440,1.5), (3840,2160,2),
                        (1080,1920,1.5), (800,1280,1.25), (768,1366,1)]:
            with self.subTest(w=w, h=h):
                factor = panel.layout_scale(w, h, dpi)
                minimum = (800,1280) if h >= w else (1344,840)
                self.assertLessEqual(factor, dpi)
                self.assertGreaterEqual(w / factor + .01, minimum[0])
                self.assertGreaterEqual(h / factor + .01, minimum[1])

    def test_primary_is_not_always_zero(self):
        left = dict(primary=False, index=0, bounds=(-1080,0,0,1920))
        main = dict(primary=True, index=1, bounds=(0,0,1920,1080))
        with patch.object(display, "list_monitors", return_value=[main]):
            self.assertEqual(display.pick_screen("secondary"), main)
        with patch.object(display, "list_monitors", return_value=[left,main]):
            self.assertEqual(display.pick_screen("secondary"), left)
            self.assertEqual(display.pick_screen("primary"), main)
        with patch.object(wininfo, "_monitors_raw", return_value=[left,main]):
            self.assertEqual(wininfo.screen_index("primary"), 1)
            self.assertEqual(wininfo.screen_index(18), 1)

    def test_browser_ownership(self):
        proc = Mock()
        proc.name.return_value = "msedge.exe"
        path = Path("C:/test/HUD")
        url = browser.app_url(9000)
        for folder, port, expected in [(path,9000,True),(path,9001,False),(str(path)+"-old",9000,False)]:
            proc.cmdline.return_value = ["msedge.exe", "--app="+browser.app_url(port),
                                         "--user-data-dir="+str(folder)]
            self.assertEqual(browser.is_hud_root(proc,path,url), expected)


class Hardware(unittest.TestCase):
    def test_distinct_engine_totals(self):
        rows = [("pid_1_luid_amd_phys_0_eng_0_engtype_3D", 30),
                ("pid_2_luid_amd_phys_0_eng_0_engtype_3D", 55),
                ("pid_1_luid_amd_phys_0_eng_1_engtype_Copy", 15),
                ("pid_3_luid_intel_phys_0_eng_0_engtype_3D", 90)]
        self.assertEqual(wddm.utilization(rows, "luid_amd_"), 85)
        self.assertEqual(wddm.utilization(rows, "luid_intel_"), 90)
        self.assertIsNone(wddm.utilization(rows, "luid_other_"))

    def test_no_vram_or_perf_counters(self):
        gpu = wddm.WindowsGPU.__new__(wddm.WindowsGPU)
        gpu.name, gpu.total, gpu.query = "Shared GPU", 0, None
        result = gpu.read()
        self.assertIsNone(result["usage"])
        self.assertIsNone(result["vram_total_mb"])
        self.assertIsNone(result["vram_used_mb"])

    def test_tone_and_silence(self):
        audio = AudioAnalyzer(config.DEFAULTS)
        tone = (.25 * np.sin(2*np.pi*440*np.arange(4096)/48000)).astype(np.float32).reshape(-1,1)
        for _ in range(22):
            audio._process(tone)
        bands = audio.snapshot()["bands"]
        self.assertEqual(len(bands), 56)
        self.assertLess(abs(audio.band_centers()[int(np.argmax(bands))]-440), 95)
        for _ in range(80):
            audio._process(np.zeros_like(tone))
        self.assertLess(max(audio.snapshot()["bands"]), .05)


class LocalAPI(CleanDirectory):
    def setUp(self):
        super().setUp()
        # Simulate a clean Windows machine without NVML/RTSS/MSI, audio or a display.
        for item, value in {
            "app.metrics.mapping_exists": False,
            "app.deps.mapping_exists": False,
            "app.mahm.Mahm.read": {"ok": False},
            "app.sensors.SensorBridge.read": {"ok": False},
            "app.native_metrics.Native.gpu": None,
            "app.native_metrics.Native.watts": None,
            "app.metrics.NvidiaSmi.read": None,
            "app.wddm.adapters": [],
            "app.wininfo._monitors_raw": [],
            "app.network.NetworkMonitor.start": None,
        }.items():
            self.stack.enter_context(patch(item, return_value=value))
        held = self.stack.enter_context(socket.socket())
        held.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        held.bind(("127.0.0.1",0))
        held.listen()
        cfg = copy.deepcopy(config.DEFAULTS)
        cfg["port"] = held.getsockname()[1]
        cfg["weather"]["enabled"] = cfg["audio"]["enabled"] = False
        self.server = server.build_server(cfg)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.hub.stop)
        self.assertNotEqual(held.getsockname()[1], self.server.server_port)
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        threading.Thread(target=self.server.serve_forever, args=(.03,),daemon=True).start()
        self.addCleanup(self.server.shutdown)

    def request(self, route, payload=None, headers=None, expected=200):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        try:
            conn.request("GET" if payload is None else "POST", route,
                         None if payload is None else json.dumps(payload), headers or {})
            response = conn.getresponse()
            self.assertEqual(response.status, expected)
            return json.loads(response.read()) if expected == 200 else None
        finally:
            conn.close()

    def test_no_providers_or_devices(self):
        self.assertEqual(self.request("/api/health")["version"], __version__)
        body = self.request("/api/snapshot")
        self.assertIsNone(body["system"]["cpu"]["temp"])
        self.assertFalse(body["system"]["gpu"]["ok"])
        self.assertFalse(body["system"]["fps"]["ok"])
        self.assertFalse(body["audio"]["enabled"])
        self.assertTrue(body["weather"]["disabled"])

    def test_agenda(self):
        item = self.request("/api/schedule", {"title":"例会","date":"2027-01-01"})["item"]
        self.assertEqual(self.request("/api/schedule")["items"][0]["title"], "例会")
        self.assertTrue(self.request("/api/schedule/delete", {"id":item["id"]})["ok"])
        self.assertFalse(self.request("/api/schedule")["items"])

    def test_loopback_only(self):
        self.request("/api/schedule", {}, {"Origin":"https://example.org"}, 403)
        self.request("/api/health", headers={"Host":"example.org"}, expected=403)
        self.request("/%2e%2e/config.json", expected=403)

    def test_stream(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        self.addCleanup(conn.close)
        with self.subTest(endpoint='stream'):
            conn.request("GET","/stream?compact=1")
            response = conn.getresponse()
            keys = []
            while len(keys) < 4:
                line = response.readline()
                self.assertTrue(line)
                if line.startswith(b"data: "):
                    keys.append(set(json.loads(line[6:])))
            self.assertIn("history", keys[0])
            self.assertIn("system", keys[1])
            self.assertIn({"audio"}, keys[2:])


if __name__ == "__main__":
    unittest.main()
