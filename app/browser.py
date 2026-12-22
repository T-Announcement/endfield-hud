"""Strict ownership and control of the HUD's own browser processes.

The HUD runs Chrome/Edge with a dedicated profile and an ``--app=`` URL.  That
pair is the only thing we are allowed to touch: never the user's normal
browser windows.  Every check below normalises paths and compares whole
arguments, so a profile such as ``...\\browser-old`` can never match
``...\\browser``.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import psutil

BROWSER_NAMES = ("chrome.exe", "msedge.exe")
PID_FILE_NAME = "browser.json"


def profile_path(cfg: dict, root: Path) -> Path:
    raw = str((cfg.get("display") or {}).get("browser_profile")
              or "%LOCALAPPDATA%\\EndfieldHUD\\browser")
    path = Path(os.path.expandvars(raw))
    if not path.is_absolute():
        path = root / path
    return path


def app_url(port: int) -> str:
    return f"http://127.0.0.1:{port}/"


def _norm(value: str) -> str:
    return value.replace("/", "\\").rstrip("\\").lower()


def _args(proc) -> list[str]:
    try:
        return list(proc.cmdline() or [])
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return []


def _user_data_dir(args: list[str]) -> str | None:
    for arg in args:
        if arg.lower().startswith("--user-data-dir="):
            return arg.split("=", 1)[1]
    return None


def _has_app(args: list[str], url: str) -> bool:
    target = _norm(url)
    for arg in args:
        if arg.lower().startswith("--app=") and _norm(arg.split("=", 1)[1]) == target:
            return True
    return False


def is_hud_root(proc, profile: Path, url: str) -> bool:
    """A browser *root* process belongs to the HUD when both flags match."""
    try:
        if (proc.name() or "").lower() not in BROWSER_NAMES:
            return False
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return False
    args = _args(proc)
    if not args:
        # Some sandboxed/launcher contexts hide the command line.  Fall back to
        # the recorded pid + start time so ownership still works, but never
        # guess from a process name alone.
        return False
    data_dir = _user_data_dir(args)
    if data_dir is None or _norm(data_dir) != _norm(str(profile)):
        return False
    return _has_app(args, url)


def find_roots(cfg: dict, root: Path, port: int) -> list:
    profile = profile_path(cfg, root)
    url = app_url(port)
    found = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            if (proc.info.get("name") or "").lower() not in BROWSER_NAMES:
                continue
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        if is_hud_root(proc, profile, url):
            found.append(proc)
    return found


def tree(root_pid: int) -> list:
    """The root process plus every descendant, and nothing else."""
    try:
        base = psutil.Process(root_pid)
    except psutil.NoSuchProcess:
        return []
    procs = [base]
    try:
        procs.extend(base.children(recursive=True))
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass
    return procs


def record(root_pid: int, profile: Path, url: str, work_dir: Path) -> None:
    try:
        proc = psutil.Process(root_pid)
        created = proc.create_time()
    except psutil.NoSuchProcess:
        return
    data = {"pid": root_pid, "created": created,
            "profile": str(profile), "url": url}
    try:
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / PID_FILE_NAME).write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass


def recorded(work_dir: Path) -> dict | None:
    try:
        data = json.loads((work_dir / PID_FILE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("pid"):
        return None
    return data


def alive_roots(cfg: dict, root: Path, port: int, work_dir: Path) -> list:
    """Recorded HUD roots that are still running and still match the profile."""
    profile = profile_path(cfg, root)
    url = app_url(port)
    result = []
    info = recorded(work_dir)
    if info:
        try:
            proc = psutil.Process(int(info["pid"]))
            # create_time guards against PID reuse by an unrelated process.
            if abs(proc.create_time() - float(info.get("created") or 0)) < 1.0:
                if is_hud_root(proc, profile, url):
                    result.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied, KeyError, TypeError, ValueError):
            pass
    return result


def stop_all(cfg: dict, root: Path, port: int, work_dir: Path,
             wait: float = 3.0) -> int:
    """Kill the HUD browser tree only. Returns how many processes were killed."""
    targets: dict[int, object] = {}
    for proc in alive_roots(cfg, root, port, work_dir):
        for child in tree(proc.pid):
            targets[child.pid] = child
    # Fallback for a lost pid file: strict flag match, never a loose substring.
    if not targets:
        for proc in find_roots(cfg, root, port):
            for child in tree(proc.pid):
                targets[child.pid] = child
    killed = 0
    for proc in targets.values():
        try:
            proc.kill()
            killed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    deadline = time.time() + wait
    while time.time() < deadline and any(p.is_running() for p in targets.values()):
        time.sleep(0.1)
    try:
        (work_dir / PID_FILE_NAME).unlink(missing_ok=True)
    except OSError:
        pass
    return killed


def private_mb(procs: list) -> float:
    """Private memory of the page-owning processes (browser + renderers)."""
    total = 0
    for proc in procs:
        args = _args(proc)
        joined = " ".join(args)
        if "--type=gpu-process" in joined or "--type=utility" in joined \
                or "--type=crashpad" in joined:
            continue
        try:
            total += proc.memory_info().private
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return total / 1048576.0
