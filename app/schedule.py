"""Persistent local agenda store for the HUD."""
from __future__ import annotations

import copy
import json
import threading
import uuid
from datetime import datetime, timedelta
from pathlib import Path


def _as_int(value, default: int, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _as_text(value, limit: int) -> str:
    return str(value or "").strip()[:limit]


class ScheduleStore:
    """Small JSON-backed agenda. All mutations are serialized by a lock."""

    def __init__(self, data_dir: Path):
        self.path = Path(data_dir) / "agenda.json"
        self._lock = threading.Lock()
        self._items: list[dict] = self._load()

    def _load(self) -> list[dict]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            items = raw.get("items") if isinstance(raw, dict) else raw
            if isinstance(items, list):
                return [item for item in items if isinstance(item, dict) and item.get("id")]
        except (OSError, ValueError):
            pass
        return []

    def _save_locked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "items": self._items}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def all(self) -> list[dict]:
        with self._lock:
            return copy.deepcopy(self._items)

    def upsert(self, payload: dict) -> dict:
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        with self._lock:
            item_id = str(payload.get("id") or "").strip()
            existing = next((item for item in self._items if item.get("id") == item_id), None)
            item = copy.deepcopy(existing) if existing else {
                "id": item_id or uuid.uuid4().hex,
                "created": now,
                "done": False,
            }
            date_text = _as_text(payload.get("date"), 10)
            if not date_text:
                date_text = datetime.now().date().isoformat()
            try:
                datetime.strptime(date_text, "%Y-%m-%d")
            except ValueError as exc:
                raise ValueError("date must be YYYY-MM-DD") from exc
            start_text = _as_text(payload.get("start"), 5) or "09:00"
            try:
                start = datetime.strptime(f"{date_text} {start_text}", "%Y-%m-%d %H:%M")
            except ValueError as exc:
                raise ValueError("start must be HH:MM") from exc
            end_text = _as_text(payload.get("end"), 5)
            if end_text:
                try:
                    end = datetime.strptime(f"{date_text} {end_text}", "%Y-%m-%d %H:%M")
                except ValueError as exc:
                    raise ValueError("end must be HH:MM") from exc
            else:
                end = start + timedelta(hours=1)
            if end <= start:
                end = start + timedelta(hours=1)
            item.update({
                "date": date_text,
                "start": start.strftime("%H:%M"),
                "end": end.strftime("%H:%M"),
                "title": _as_text(payload.get("title"), 120) or "未命名日程",
                "place": _as_text(payload.get("place"), 80),
                "notes": _as_text(payload.get("notes"), 500),
                "importance": "important" if payload.get("importance") == "important" else "normal",
                "remind_before": _as_int(payload.get("remind_before"), 10, 0, 1440),
                "remind_count": _as_int(payload.get("remind_count"), 1, 0, 10),
                "remind_every": _as_int(payload.get("remind_every"), 5, 1, 1440),
                "done": bool(payload.get("done", item.get("done", False))),
                "updated": now,
            })
            if existing:
                self._items[self._items.index(existing)] = item
            else:
                self._items.append(item)
            self._items.sort(key=lambda entry: (entry.get("date", ""), entry.get("start", "")))
            self._save_locked()
            return copy.deepcopy(item)

    def delete(self, item_id: str) -> bool:
        with self._lock:
            before = len(self._items)
            self._items = [item for item in self._items if item.get("id") != item_id]
            if len(self._items) == before:
                return False
            self._save_locked()
            return True
