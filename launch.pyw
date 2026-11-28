"""Windowless launcher: ensure one server, then put the HUD on the chosen screen."""
from __future__ import annotations

import logging
import os
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app.config import WORK_DIR, load_config  # noqa: E402
from app.display import open_hud, set_dpi_awareness  # noqa: E402
from app.server import run, setup_logging  # noqa: E402

LOG = logging.getLogger("endfield.launcher")


def port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.6):
            return True
    except OSError:
        return False


def wait_server(host: str, port: int, timeout: float = 25.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://{host}:{port}/api/health", timeout=1.0) as response:
                if response.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


def main() -> None:
    set_dpi_awareness()
    setup_logging()
    cfg = load_config()
    host = cfg.get("host", "127.0.0.1")
    port = int(cfg.get("port", 8765))

    if port_open(host, port):
        LOG.info("HUD server already running on %s:%s", host, port)
        try:
            open_hud(cfg, port, no_activate=False)
        except Exception:
            LOG.exception("could not open HUD window")
        return

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    (WORK_DIR / "hud.pid").write_text(str(os.getpid()), encoding="ascii")

    def starter() -> None:
        if wait_server(host, port):
            try:
                open_hud(cfg, port, no_activate=False)
            except Exception:
                LOG.exception("could not open HUD window")
        else:
            LOG.error("server did not become ready in time")

    threading.Thread(target=starter, name="starter", daemon=True).start()
    LOG.info("starting server on %s:%s (pid=%s)", host, port, os.getpid())
    try:
        run(cfg)
    except OSError as exc:
        LOG.error("server failed to start: %s", exc)
    finally:
        try:
            if (WORK_DIR / "hud.pid").read_text(encoding="ascii").strip() == str(os.getpid()):
                (WORK_DIR / "hud.pid").unlink(missing_ok=True)
        except Exception:
            pass


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import tempfile
        import traceback
        try:
            path = Path(tempfile.gettempdir()) / "EndfieldHUD-bootstrap.log"
            path.write_text(traceback.format_exc(), encoding="utf-8")
        except Exception:
            pass
        raise
