"""Start one local data server and one dashboard in this Windows session."""
from __future__ import annotations

import ctypes as c
import logging
import os
import subprocess
import threading

# Small FFTs do not need a pool of BLAS workers.
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OPENBLAS_DEFAULT_NUM_THREADS"] = "1"

from app import __version__, browser
from app.config import ROOT, WORK_DIR, load_config
from app.display import find_window, focus_window, open_hud, set_dpi_awareness
from app.panel import BrowserExited, NATIVE, run_panel
from app.server import build_server, setup_logging

LOG = logging.getLogger("endfield.launcher")


def ensure_runtime():
    """Offer the bundled Microsoft bootstrapper only on machines without WebView2."""
    loader = c.WinDLL(str(NATIVE / "WebView2Loader.dll"))
    version = c.c_void_p()
    check = loader.GetAvailableCoreWebView2BrowserVersionString
    if check(None, c.byref(version)) >= 0 and version:
        c.windll.ole32.CoTaskMemFree(version)
        return
    installer = NATIVE / "MicrosoftEdgeWebview2Setup.exe"
    if installer.is_file() and c.windll.user32.MessageBoxW(
            None, "未检测到 WebView2。是否联网安装微软运行库？\n选择“否”将尝试用已安装的 Edge 或 Chrome 打开。",
            "ENDFIELD HUD 2.0", 0x24) == 6:
        if subprocess.run([str(installer), "/silent", "/install"]).returncode == 0:
            return
    raise OSError("WebView2 runtime missing")


def run_browser(cfg, port, closing):
    """Fallback for hosts without a working WebView2 Runtime."""
    if cfg["display"].get("browser") == "webview2":
        cfg["display"]["browser"] = "auto"
    cfg["display"]["browser_profile"] = str(WORK_DIR / "fallback")
    info = open_hud(cfg, port, no_activate=False)
    if not info.get("hwnd"):
        raise RuntimeError("未找到可用窗口。请安装 Microsoft Edge WebView2 Runtime。")
    while not closing.wait(2):
        if not browser.alive_roots(cfg, ROOT, port, WORK_DIR):
            return


def run_dashboard(cfg):
    server = build_server(cfg)
    port = server.server_port
    closing = threading.Event()
    server.panel_closed = closing
    thread = threading.Thread(target=server.serve_forever, args=(0.2,), daemon=True, name="http")
    thread.start()
    fallback = False
    try:
        if cfg["display"]["browser"] in ("auto", "webview2"):
            try:
                ensure_runtime()
                profile = WORK_DIR / "panel"
                profile.mkdir(parents=True, exist_ok=True)
                try:
                    run_panel(cfg, browser.app_url(port), profile, closing.is_set)
                except BrowserExited:
                    LOG.warning("WebView2 closed unexpectedly, retrying once")
                    if not closing.wait(1):
                        run_panel(cfg, browser.app_url(port), profile, closing.is_set)
                return
            except OSError:
                if closing.is_set():
                    return
                LOG.warning("Embedded view unavailable, trying browser", exc_info=True)
        fallback = True
        run_browser(cfg, port, closing)
    finally:
        server.shutdown()
        thread.join()
        server.hub.stop()
        server.server_close()
        if fallback:
            browser.stop_all(cfg, ROOT, port, WORK_DIR)


def main():
    set_dpi_awareness()
    create = c.windll.kernel32.CreateMutexW
    create.restype = c.c_void_p
    mutex = create(None, False, r"Local\EndfieldHUD.v2")
    if not mutex:
        raise c.WinError()
    if c.windll.kernel32.GetLastError() == 183:
        hwnd = find_window()
        if hwnd:
            focus_window(hwnd)
        return
    try:
        setup_logging()
        cfg = load_config()
        tmp = WORK_DIR / "temp"
        tmp.mkdir(exist_ok=True)
        os.environ["TEMP"] = os.environ["TMP"] = str(tmp)
        LOG.info("Starting Endfield HUD %s (pid=%s)", __version__, os.getpid())
        run_dashboard(cfg)
    finally:
        c.windll.kernel32.CloseHandle(c.c_void_p(mutex))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        LOG.exception("Launch failed")
        c.windll.user32.MessageBoxW(None, f"无法打开 HUD。\n{exc}\n\n日志目录：{WORK_DIR}",
                                    "ENDFIELD HUD 2.0", 0x10)
