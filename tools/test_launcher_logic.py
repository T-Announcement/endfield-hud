"""Exercise the launcher code path without creating a real browser window."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app.display as display  # noqa: E402
from app.config import load_config  # noqa: E402

cfg = load_config()
screen = {"device": r"\\.\DISPLAY1", "primary": False, "bounds": (2560, 0, 4240, 1050), "work": (2560, 0, 4240, 1050)}
calls = {"place": None, "focus": None, "args": None}

display.pick_screen = lambda mode: screen
display.find_browser = lambda _cfg: r"C:\Program Files\Google\Chrome\Application\chrome.exe"
display.place_window = lambda hwnd, bounds, no_activate=True: calls.update(place=(hwnd, bounds))
display.focus_window = lambda hwnd: calls.update(focus=hwnd)


class FakePopen:
    def __init__(self, args, **kwargs):
        calls["args"] = args


display.subprocess.Popen = FakePopen  # type: ignore[assignment]

state = {"calls": 0}


def fake_find_window(title):
    state["calls"] += 1
    if state["calls"] == 1:
        return None  # no existing HUD
    return 424242  # the newly launched window


display.find_window = fake_find_window  # type: ignore[assignment]
display.time.sleep = lambda _s: None  # type: ignore[assignment]

result = display.open_hud(cfg, 8765, no_activate=True)
args = calls["args"] or []
checks = [
    ("launcher returns launch", result.get("mode") == "launch", str(result)),
    ("launcher positions window", calls["place"] == (424242, (2560, 0, 4240, 1050)), str(calls["place"])),
    ("app url", "--app=http://127.0.0.1:8765/" in args, " ".join(args)),
    ("secondary geometry", "--window-position=2560,0" in args and "--window-size=1680,1050" in args, " ".join(args)),
    ("dedicated profile", any(arg.startswith("--user-data-dir=") and "browser" in arg for arg in args), " ".join(args)),
]

state["calls"] = 0
find_calls = []


def existing_find_window(title):
    find_calls.append(title)
    return 777


display.find_window = existing_find_window  # type: ignore[assignment]
display.focus_window = lambda hwnd: calls.update(focus=hwnd)
result2 = display.open_hud(cfg, 8765, no_activate=True)
checks.append(("launcher focuses existing HUD", result2.get("mode") == "focus" and calls["focus"] == 777, str(result2)))
checks.append(("existing lookup uses full HUD title", find_calls and find_calls[0] == display.HUD_TITLE, str(find_calls[:1])))

failed = 0
for name, ok, detail in checks:
    print(("PASS" if ok else "FAIL") + f"  {name}  — {detail}")
    failed += 0 if ok else 1
print(f"{len(checks) - failed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
