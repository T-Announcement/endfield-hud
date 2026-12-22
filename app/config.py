"""Endfield HUD – configuration loader."""
from __future__ import annotations

import copy
import json
import logging
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_ROOT = ROOT / "web"
FROZEN = bool(getattr(sys, "frozen", False))


def _writable_base(exe_dir: Path) -> Path:
    """Prefer data next to the exe, but never crash in a protected folder."""
    fallback = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "EndfieldHUD"
    for base in (exe_dir, fallback):
        try:
            data = base / "data"
            data.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=data):
                pass
            return base
        except OSError:
            continue
    home = Path.home() / "EndfieldHUD"
    (home / "data").mkdir(parents=True, exist_ok=True)
    return home


if FROZEN:
    # Portable layout: data next to the executable when that folder is
    # writable; otherwise use LocalAppData so launching from a protected
    # folder (Default desktop, Program Files, read-only media) still works.
    DATA_DIR = _writable_base(Path(sys.executable).resolve().parent) / "data"
    WORK_DIR = DATA_DIR / "work"
    CONFIG_PATH = DATA_DIR / "config.json"
else:
    # Keep source checkout data self-contained.
    DATA_DIR = ROOT / "data"
    WORK_DIR = DATA_DIR / "work"
    CONFIG_PATH = DATA_DIR / "config.json"

DEFAULTS: dict = {'host': '127.0.0.1',
 'port': 8765,
 'weather': {'enabled': True,
             'auto_location': True,
             'city': '',
             'latitude': None,
             'longitude': None,
             'timezone': 'auto',
             'refresh_minutes': 10},
 'audio': {'enabled': True, 'bands': 56, 'wave_points': 64, 'samplerate': 48000},
 'display': {'mode': 'secondary',
             'fullscreen': True,
             'browser': 'auto',
             'panel_scale': 'auto'},
 'fps': {'auto_start_rtss': False, 'screen': 'primary'},
 'afterburner': {'auto_start': False, 'gpu_prefix': 'GPU1'},
 'fps_ignore': ['chrome.exe',
                'msedge.exe',
                'msedgewebview2.exe',
                'firefox.exe',
                'DesktopOverlayHost.exe',
                'DesktopOverlayHost64.exe',
                'explorer.exe',
                'dwm.exe'],
 'network': {'latency_probe': True}}


def _merge(base: dict, override: dict) -> dict:
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
    return base


def load_config(path: str | Path | None = None) -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    p = Path(path) if path else CONFIG_PATH
    if not p.exists() and path is None:
        bundled = ROOT / "config-public.json"
        if bundled.exists():
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(bundled, p)
            except Exception:
                pass
    if p.exists():
        try:
            _merge(cfg, json.loads(p.read_text(encoding="utf-8-sig")))
        except Exception as exc:  # noqa: BLE001 - bad config must not kill the HUD
            logging.getLogger("endfield.config").warning("Invalid configuration (%s), using defaults",
                                                         type(exc).__name__)
    # Old public installers used fixed host, hardware and location defaults.
    cfg["host"] = "127.0.0.1"
    for key, default in DEFAULTS.items():
        if not isinstance(cfg.get(key), type(default)):
            cfg[key] = copy.deepcopy(default)
    cfg["fps_ignore"] = [x for x in cfg["fps_ignore"] if isinstance(x, str)]
    if not 1 <= cfg["port"] <= 65535 or isinstance(cfg["port"], bool):
        cfg["port"] = DEFAULTS["port"]
    for key, lo, hi in (("bands", 8, 128), ("wave_points", 8, 512), ("samplerate", 8000, 192000)):
        raw = cfg["audio"].get(key)
        if not isinstance(raw, int) or not lo <= raw <= hi:
            cfg["audio"][key] = DEFAULTS["audio"][key]
    weather = cfg["weather"]
    if type(weather.get("refresh_minutes")) is not int or not 1 <= weather["refresh_minutes"] <= 1440:
        weather["refresh_minutes"] = 10
    for key in ("browser", "mode", "panel_scale"):
        if not isinstance(cfg["display"].get(key), (int, float, str)):
            cfg["display"][key] = DEFAULTS["display"][key]
    # 2.0 consumes optional shared sources, never starts them on the user's behalf.
    cfg["afterburner"]["auto_start"] = False
    cfg["fps"]["auto_start_rtss"] = False
    cfg["power"] = {"total_estimate": False}
    cfg["ui"] = {"show_power": True}
    if cfg["display"]["browser"] not in ("auto", "webview2", "edge", "chrome"):
        cfg["display"]["browser"] = "auto"
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    return cfg
