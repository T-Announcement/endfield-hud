"""Local HTTP server: static HUD + Server-Sent Events telemetry stream."""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import __version__
from .audio import AudioAnalyzer
from .config import DATA_DIR, WEB_ROOT, WORK_DIR, load_config
from .deps import ensure_sources
from .metrics import Collector
from .schedule import ScheduleStore

LOG = logging.getLogger("endfield")

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".woff2": "font/woff2",
    ".ico": "image/x-icon",
}


def setup_logging(verbose: bool = False) -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    LOG.setLevel(logging.DEBUG if verbose else logging.INFO)
    LOG.handlers.clear()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    file_handler = logging.FileHandler(WORK_DIR / "app.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    LOG.addHandler(file_handler)
    if sys.stderr is not None:
        stream = logging.StreamHandler()
        stream.setFormatter(formatter)
        LOG.addHandler(stream)


class Hub:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.started = time.time()
        self.pid = os.getpid()
        self.collector = Collector(cfg)
        self.system = self.collector.collect()
        self.weather = self.collector.weather.get()
        self.schedule = ScheduleStore(DATA_DIR)
        self.history: deque = deque(maxlen=90)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="metrics", daemon=True)
        self._thread.start()
        threading.Thread(target=self._sources, name="sources", daemon=True).start()

    def _sources(self) -> None:
        result = ensure_sources(self.cfg, log=LOG.info)
        LOG.info("sources: %s", result)

    def _loop(self) -> None:
        while not self._stop.is_set():
            started = time.time()
            try:
                system = self.collector.collect()
                weather = self.collector.weather.get()
                with self._lock:
                    self.system = system
                    self.weather = weather
                    fps = system.get("fps") or {}
                    self.history.append({
                        "ts": system["ts"],
                        "cpu": (system.get("cpu") or {}).get("usage"),
                        "gpu": (system.get("gpu") or {}).get("usage"),
                        "fps": fps.get("fps") if fps.get("ok") else None,
                    })
            except Exception:  # noqa: BLE001
                LOG.exception("metrics collection failed")
            self._stop.wait(max(0.2, 1.0 - (time.time() - started)))

    def stop(self) -> None:
        self._stop.set()
        self.collector.close()

    def frame(self) -> dict:
        with self._lock:
            system = self.system
            weather = self.weather
        return {
            "v": 1,
            "ts": time.time(),
            "server": {
                "version": __version__,
                "pid": self.pid,
                "uptime_s": int(time.time() - self.started),
                "port": self.cfg.get("port"),
            },
            "system": system,
            "weather": weather,
            "audio": self.collector.audio.snapshot(),
        }

    def init_payload(self) -> dict:
        with self._lock:
            return {"history": list(self.history)}


class Handler(BaseHTTPRequestHandler):
    server_version = "EndfieldHUD/" + __version__

    def log_message(self, fmt: str, *args) -> None:  # noqa: A003
        LOG.debug("%s - %s", self.client_address[0], fmt % args)

    @property
    def hub(self) -> Hub:
        return self.server.hub  # type: ignore[attr-defined]

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/stream":
            self._stream()
            return
        if path == "/api/snapshot":
            self._json(self.hub.frame())
            return
        if path == "/api/health":
            self._json({"ok": True, "version": __version__, "pid": self.hub.pid,
                        "uptime_s": int(time.time() - self.hub.started)})
            return
        if path == "/api/schedule":
            self._json({"ok": True, "items": self.hub.schedule.all()})
            return
        self._static(path)

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/fps_screen":
            try:
                length = int(self.headers.get("Content-Length") or 0)
                payload = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                index = self.hub.collector.set_fps_screen(payload.get("index"))
                self._json({"ok": True, "index": index})
            except Exception as exc:  # noqa: BLE001
                self.send_error(400, str(exc))
            return
        if path == "/api/quit":
            self._json({"ok": True, "bye": True})
            threading.Thread(target=self.server.shutdown, name="shutdown", daemon=True).start()
            return
        if path in ("/api/schedule", "/api/schedule/delete"):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                payload = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                if path == "/api/schedule/delete":
                    deleted = self.hub.schedule.delete(str(payload.get("id") or ""))
                    self._json({"ok": deleted})
                else:
                    item = self.hub.schedule.upsert(payload)
                    self._json({"ok": True, "item": item})
            except Exception as exc:  # noqa: BLE001
                self.send_error(400, str(exc))
            return
        self.send_error(404)

    def _json(self, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _static(self, path: str) -> None:
        if path in ("", "/"):
            path = "/index.html"
        target = (WEB_ROOT / unquote(path).lstrip("/")).resolve()
        try:
            target.relative_to(WEB_ROOT.resolve())
        except ValueError:
            self.send_error(403)
            return
        if not target.is_file():
            self.send_error(404)
            return
        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _stream(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        try:
            self.wfile.write(b": endfield hud stream\n\n")
            init = json.dumps(self.hub.init_payload(), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.wfile.write(b"event: init\ndata: " + init + b"\n\n")
            self.wfile.flush()
            while not self.hub._stop.is_set():  # noqa: SLF001 - owned by this process
                frame = self.hub.frame()
                data = json.dumps(frame, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                self.wfile.write(b"data: " + data + b"\n\n")
                self.wfile.flush()
                time.sleep(0.1)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass


def build_server(cfg: dict) -> ThreadingHTTPServer:
    host = cfg.get("host", "127.0.0.1")
    port = int(cfg.get("port", 8765))
    hub = Hub(cfg)
    hub.start()
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    httpd.hub = hub  # type: ignore[attr-defined]
    LOG.info("HUD listening on http://%s:%s", host, port)
    return httpd


def run(cfg: dict) -> None:
    httpd = build_server(cfg)
    try:
        httpd.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        LOG.info("interrupted")
    finally:
        httpd.hub.stop()  # type: ignore[attr-defined]
        httpd.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Endfield HUD server")
    parser.add_argument("--config", default=None)
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    setup_logging(args.verbose)
    cfg = load_config(args.config)
    if args.host:
        cfg["host"] = args.host
    if args.port:
        cfg["port"] = args.port
    LOG.info("starting Endfield HUD v%s", __version__)
    run(cfg)


if __name__ == "__main__":
    main()
