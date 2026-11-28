"""Endfield HUD – configuration loader."""
from __future__ import annotations

import copy
import json
import os
import shutil
import sys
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
            probe = data / ".write-test"
            probe.write_text("ok", encoding="ascii")
            probe.unlink()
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
    # Keep the source checkout self-contained; packaged builds use LocalAppData.
    DATA_DIR = ROOT
    WORK_DIR = ROOT / "work"
    CONFIG_PATH = ROOT / "config.json"

DEFAULTS: dict = {
    "host": "127.0.0.1",
    "port": 8765,
    "weather": {
        "city": "北京 · 海淀",
        "latitude": 39.98,
        "longitude": 116.31,
        "timezone": "Asia/Shanghai",
        "refresh_minutes": 10,
        "auto_location": False,
    },
    "audio": {
        "enabled": True,
        "bands": 56,
        "wave_points": 64,
        "samplerate": 48000,
    },
    "afterburner": {
        "auto_start": True,
        "install_dir": "C:\\Program Files (x86)\\MSI Afterburner",
        "rtss_dir": "C:\\Program Files (x86)\\RivaTuner Statistics Server",
        "gpu_prefix": "GPU1",
        "gpu_match": "NVIDIA",
    },
    "display": {
        "mode": "secondary",
        "fullscreen": True,
        "browser": "auto",
        "browser_profile": "%LOCALAPPDATA%\\EndfieldHUD\\browser",
    },
    "power": {
        "total_estimate": False,
    },
    "ui": {
        "show_power": False,
    },
    "fps_ignore": ["chrome.exe", "msedge.exe", "firefox.exe", "explorer.exe", "dwm.exe"],
}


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
    if not p.exists() and path is None and FROZEN:
        bundled = ROOT / "config.json"
        if bundled.exists():
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(bundled, p)
            except Exception:
                pass
    if p.exists():
        try:
            _merge(cfg, json.loads(p.read_text(encoding="utf-8")))
        except Exception as exc:  # noqa: BLE001 - bad config must not kill the HUD
            print(f"[config] ignored invalid {p}: {exc}")
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    return cfg
