"""Read-only network status: default interface, throughput, Wi-Fi and latency."""
from __future__ import annotations

import re
import socket
import subprocess
import threading
import time

import psutil

from .text import decode_windows_text

CREATE_NO_WINDOW = 0x08000000


class NetworkMonitor:
    def __init__(self, latency_probe=True) -> None:
        self.latency_probe = latency_probe
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._iface = ""
        self._ip = ""
        self._ssid = ""
        self._signal = None
        self._band = ""
        self._link_mbps = 0
        self._rx_mbps = 0.0
        self._tx_mbps = 0.0
        self._ping_ms = None
        self._online = False
        self._last_rx = None
        self._last_tx = None
        self._last_io = 0.0
        self._last_latency = 0.0
        self._last_wifi = 0.0
        self._data = {
            "ok": False,
            "iface": "",
            "ip": "",
            "ssid": "",
            "signal": None,
            "band": "",
            "link_mbps": 0,
            "rx_mbps": 0.0,
            "tx_mbps": 0.0,
            "ping_ms": None,
            "online": False,
            "updated": None,
        }

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._loop, name="network", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        self._detect_interface()
        while not self._stop.is_set():
            now = time.time()
            self._sample_io(now)
            if self.latency_probe and now - self._last_latency >= 5:
                self._measure_latency()
            if now - self._last_wifi >= 30:
                previous = self._iface
                self._detect_interface()
                self._read_wifi()
                if self._iface != previous:
                    self._last_io = 0
                    self._last_rx = self._last_tx = None
            self._stop.wait(1.0)

    def _detect_interface(self) -> None:
        ip = ""
        try:
            # UDP connect selects a route without transmitting a datagram.
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.connect(("223.5.5.5", 53))
                ip = probe.getsockname()[0]
        except Exception:
            pass
        iface = ""
        try:
            for name, addrs in psutil.net_if_addrs().items():
                for addr in addrs:
                    if addr.family == socket.AF_INET and addr.address == ip:
                        iface = name
                        break
                if iface:
                    break
        except Exception:
            pass
        if not iface:
            try:
                interfaces = psutil.net_if_stats()
            except OSError:
                interfaces = {}
            for name, stats in interfaces.items():
                if stats.isup and not name.lower().startswith("loopback"):
                    iface = name
                    break
        self._iface = iface
        self._ip = ip
        try:
            stats = psutil.net_if_stats().get(iface)
            self._link_mbps = int(stats.speed) if stats and stats.speed else 0
        except Exception:
            self._link_mbps = 0

    def _wifi_iface(self) -> str:
        """Return the actual Windows adapter name for Wi-Fi when possible."""
        try:
            for name, stats in psutil.net_if_stats().items():
                if not stats.isup:
                    continue
                lowered = name.lower()
                if "wlan" in lowered or "wi-fi" in lowered or "wifi" in lowered:
                    return name
        except Exception:
            pass
        return self._iface or "WLAN"

    def _read_wifi(self) -> None:
        self._last_wifi = time.time()
        self._ssid, self._signal, self._band = "", None, ""
        try:
            out = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True,
                                 timeout=4, creationflags=CREATE_NO_WINDOW).stdout
            text = decode_windows_text(out)
        except Exception:
            return
        ssid = re.search(r"^\s*SSID\s*:\s*(.+?)\s*$", text, re.MULTILINE)
        # netsh is localized; match the values instead of the (possibly Chinese) labels.
        signal = re.search(r":\s*(\d{1,3})%\s*$", text, re.MULTILINE)
        band = re.search(r":\s*([\d.]+\s*GHz)\s*$", text, re.MULTILINE)
        if ssid:
            self._ssid = ssid.group(1).strip()
        else:
            # netsh keeps the last SSID in some localized/disconnected states;
            # do not let a stale Wi-Fi name make the UI look online.
            self._ssid = ""
            self._signal = None
            self._band = ""
        if signal:
            self._signal = int(signal.group(1))
        if band:
            self._band = band.group(1).strip()
        if self._iface and self._iface != self._wifi_iface():
            self._ssid, self._signal, self._band = "", None, ""

    def _measure_latency(self) -> None:
        self._last_latency = time.time()
        latency = None
        for host, port in (("223.5.5.5", 53), ("1.1.1.1", 53)):
            started = time.perf_counter()
            try:
                sock = socket.create_connection((host, port), timeout=1.2)
                latency = (time.perf_counter() - started) * 1000.0
                sock.close()
                break
            except Exception:
                continue
        self._ping_ms = round(latency, 1) if latency is not None else None
        # A cached SSID is not connectivity: require a real TCP round-trip.
        self._online = latency is not None

    def _sample_io(self, now: float) -> None:
        try:
            counters = psutil.net_io_counters(pernic=True).get(self._iface)
        except Exception:
            counters = None
        if counters is None:
            return
        if self._last_rx is not None and now > self._last_io:
            elapsed = max(0.001, now - self._last_io)
            self._rx_mbps = max(0.0, (counters.bytes_recv - self._last_rx) * 8.0 / 1e6 / elapsed)
            self._tx_mbps = max(0.0, (counters.bytes_sent - self._last_tx) * 8.0 / 1e6 / elapsed)
        self._last_rx = counters.bytes_recv
        self._last_tx = counters.bytes_sent
        self._last_io = now

    def snapshot(self) -> dict:
        with self._lock:
            self._data.update({
                "ok": self._online,
                "iface": self._iface,
                "ip": self._ip,
                "ssid": self._ssid,
                "signal": self._signal,
                "band": self._band,
                "link_mbps": self._link_mbps,
                "rx_mbps": round(self._rx_mbps, 2),
                "tx_mbps": round(self._tx_mbps, 2),
                "ping_ms": self._ping_ms,
                "online": self._online if self.latency_probe else None,
                "updated": time.time(),
            })
            return dict(self._data)
