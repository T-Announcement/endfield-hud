"""Open-Meteo weather client with a local cache (no API key, no personal data sent)."""
from __future__ import annotations

import json
import logging
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

LOG = logging.getLogger("endfield.weather")

WMO_TEXT = {
    0: "晴", 1: "大部晴朗", 2: "多云", 3: "阴",
    45: "有雾", 48: "雾凇",
    51: "小毛毛雨", 53: "毛毛雨", 55: "强毛毛雨",
    56: "冻毛毛雨", 57: "强冻毛毛雨",
    61: "小雨", 63: "中雨", 65: "大雨",
    66: "冻雨", 67: "强冻雨",
    71: "小雪", 73: "中雪", 75: "大雪", 77: "米雪",
    80: "阵雨", 81: "中阵雨", 82: "强阵雨",
    85: "阵雪", 86: "强阵雪",
    95: "雷暴", 96: "雷暴伴冰雹", 99: "强雷暴伴冰雹",
}


def weather_text(code: int) -> str:
    if code in WMO_TEXT:
        return WMO_TEXT[code]
    if 60 <= code <= 69:
        return "雨"
    if 70 <= code <= 79:
        return "雪"
    if 80 <= code <= 82:
        return "阵雨"
    if 85 <= code <= 86:
        return "阵雪"
    if 95 <= code <= 99:
        return "雷暴"
    return "未知"


def weather_icon(code: int) -> str:
    if code in (0, 1):
        return "clear"
    if code == 2:
        return "partly"
    if code == 3:
        return "overcast"
    if code in (45, 48):
        return "fog"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow"
    if 95 <= code <= 99:
        return "storm"
    if 51 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    return "overcast"


def aqi_level(aqi: float | None) -> str:
    if aqi is None:
        return "--"
    if aqi <= 50:
        return "优"
    if aqi <= 100:
        return "良"
    if aqi <= 150:
        return "轻度污染"
    if aqi <= 200:
        return "中度污染"
    if aqi <= 300:
        return "重度污染"
    return "严重污染"


def local_alert(days: list[dict], aqi: float | None) -> dict:
    labels: list[str] = []
    level = "none"
    if days:
        today = days[0]
        if today.get("max") is not None and today["max"] >= 35:
            labels.append("高温")
            level = "high" if today["max"] >= 37 else "medium"
        if today.get("min") is not None and today["min"] <= -10:
            labels.append("低温")
            level = "medium"
        if today.get("wind") is not None and today["wind"] >= 10.8:
            labels.append("大风")
            level = "high" if today["wind"] >= 17.2 else "medium"
        if today.get("precip") is not None and today["precip"] >= 25:
            labels.append("暴雨")
            level = "high" if today["precip"] >= 50 else "medium"
        if today.get("code") is not None and 95 <= today["code"] <= 99:
            labels.append("雷暴")
            level = "high"
    if aqi is not None and aqi >= 150:
        labels.append("空气污染")
        level = "high" if aqi >= 200 else "medium"
    if not labels:
        return {"level": "none", "text": "无极端天气预警"}
    return {"level": level, "text": " / ".join(labels[:2]) + "预警"}


class Weather:
    def __init__(self, cfg: dict, work_dir: Path):
        self.cfg = cfg
        self.work_dir = work_dir
        self.cache_path = work_dir / "weather_cache.json"
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_ok = 0.0
        self._last_try = 0.0
        self._located = False
        self._located_at = 0.0
        self._data = {
            "ok": False, "stale": True, "city": cfg.get("city", ""),
            "text": "同步中", "icon": "overcast", "temp": None,
            "error": None, "updated": None, "days": [],
        }
        if self.cfg.get("enabled", True):
            self._load_cache()
        else:
            self._data.update(disabled=True, text="气象已关闭")

    def _locate(self) -> None:
        """Resolve an approximate location from the public IP once.

        Cache the result locally to avoid repeat lookups on short restarts.
        """
        cache_path = self.work_dir / "location.json"
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if (time.time() - cache_path.stat().st_mtime < 86400 and cached.get("latitude") is not None and cached.get("longitude") is not None):
                self._apply_location(cached)
                return
        except Exception:
            pass

        endpoints = (
            ("https://ipwho.is/", "ipwho"),
            ("https://ipapi.co/json/", "ipapi"),
        )
        for url, kind in endpoints:
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "EndfieldHUD/2.0 (+local)"})
                with urllib.request.urlopen(request, timeout=8) as response:
                    raw = json.loads(response.read().decode("utf-8"))
                if kind == "ipwho" and not raw.get("success", False):
                    continue
                if kind == "ipapi" and raw.get("error"):
                    continue
                lat = raw.get("latitude")
                lon = raw.get("longitude")
                if lat is None or lon is None:
                    continue
                city = str(raw.get("city") or "").strip()
                region = str(raw.get("region") or "").strip()
                tz = raw.get("timezone") or {}
                if isinstance(tz, dict):
                    tz = tz.get("id")
                data = {
                    "city": city,
                    "region": region,
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "timezone": tz or self.cfg.get("timezone", "auto"),
                }
                self._apply_location(data)
                try:
                    cache_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                except Exception:
                    pass
                return
            except Exception as exc:  # noqa: BLE001
                LOG.warning("geolocation via %s failed: %s", url, exc)
        raise RuntimeError("无法自动定位，请手动设置天气城市")

    def _apply_location(self, data: dict) -> None:
        city = str(data.get("city") or "").strip()
        region = str(data.get("region") or "").strip()
        label = city
        if region and region != city:
            label = f"{city} · {region}" if city else region
        if not label:
            label = "自动定位"
        self.cfg["city"] = label
        self.cfg["latitude"] = float(data["latitude"])
        self.cfg["longitude"] = float(data["longitude"])
        if data.get("timezone"):
            self.cfg["timezone"] = str(data["timezone"])
        self._data["city"] = label
        self._located = True
        self._located_at = time.time()

    def _load_cache(self) -> None:
        try:
            if self.cache_path.exists():
                cached = json.loads(self.cache_path.read_text(encoding="utf-8"))
                if (cached.get("temp") is not None and cached.get("wind_unit") == "ms"
                        and isinstance(cached.get("updated"), (float, int))
                        and isinstance(cached.get("days"), list)
                        and all(isinstance(d, dict) for d in cached["days"])):
                    cached["stale"] = True
                    cached["ok"] = True
                    with self._lock:
                        self._data = cached
                    self._last_ok = float(cached.get("updated") or 0)
        except Exception:
            pass

    def start(self) -> None:
        if not self.cfg.get("enabled", True):
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, name="weather", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.is_set():
            delay = max(120, int(self.cfg.get("refresh_minutes", 10)) * 60)
            try:
                self.refresh()
                LOG.info("weather refreshed: %s %s°C", self._data.get("text"), self._data.get("temp"))
            except Exception as exc:  # noqa: BLE001
                self._fail(exc)
                LOG.warning("weather refresh failed: %s", exc)
                delay = 60
            self._stop.wait(delay)

    def _fail(self, exc: Exception) -> None:
        with self._lock:
            self._data["ok"] = bool(self._data.get("temp") is not None)
            self._data["stale"] = True
            self._data["error"] = f"{type(exc).__name__}: {exc}"
        self._last_try = time.time()

    def refresh(self) -> bool:
        if self.cfg.get("auto_location") and (not self._located or time.time() - self._located_at >= 86400):
            self._locate()
        lat = self.cfg.get("latitude")
        lon = self.cfg.get("longitude")
        if lat is None or lon is None:
            raise RuntimeError("天气坐标未设置")
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,weather_code,sunrise,sunset,wind_speed_10m_max,precipitation_sum",
            "timezone": self.cfg.get("timezone", "auto"),
            "forecast_days": 6,
            "wind_speed_unit": "ms",
        }
        url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(url, headers={"User-Agent": "EndfieldHUD/2.0 (+local)"})
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))

        aqi = None
        pm25 = None
        pm10 = None
        try:
            aqi_params = {
                "latitude": lat,
                "longitude": lon,
                "current": "us_aqi,pm2_5,pm10",
                "timezone": self.cfg.get("timezone", "auto"),
            }
            aqi_url = "https://air-quality-api.open-meteo.com/v1/air-quality?" + urllib.parse.urlencode(aqi_params)
            aqi_request = urllib.request.Request(aqi_url, headers={"User-Agent": "EndfieldHUD/2.0 (+local)"})
            with urllib.request.urlopen(aqi_request, timeout=12) as response:
                aqi_payload = json.loads(response.read().decode("utf-8")).get("current") or {}
            aqi = aqi_payload.get("us_aqi")
            pm25 = aqi_payload.get("pm2_5")
            pm10 = aqi_payload.get("pm10")
        except Exception as exc:  # noqa: BLE001 - AQI is optional
            LOG.warning("air quality refresh failed: %s", exc)

        current = payload["current"]
        daily = payload["daily"]
        code = int(current["weather_code"])
        days = []
        for i in range(min(6, len(daily["time"]))):
            dcode = int(daily["weather_code"][i])
            days.append({
                "date": daily["time"][i],
                "max": daily["temperature_2m_max"][i],
                "min": daily["temperature_2m_min"][i],
                "wind": daily.get("wind_speed_10m_max", [None] * 6)[i],
                "precip": daily.get("precipitation_sum", [None] * 6)[i],
                "code": dcode,
                "text": weather_text(dcode),
                "icon": weather_icon(dcode),
            })

        data = {
            "ok": True,
            "stale": False,
            "city": self.cfg.get("city", ""),
            "temp": current["temperature_2m"],
            "feels": current["apparent_temperature"],
            "humidity": current["relative_humidity_2m"],
            "wind": current["wind_speed_10m"],
            "wind_unit": "ms",
            "code": code,
            "text": weather_text(code),
            "icon": weather_icon(code),
            "is_day": bool(current.get("is_day", 1)),
            "precip": current.get("precipitation", 0),
            "aqi": aqi,
            "pm25": pm25,
            "pm10": pm10,
            "aqi_level": aqi_level(aqi),
            "alert": local_alert(days, aqi),
            "today": {"max": days[0]["max"], "min": days[0]["min"]} if days else None,
            "days": days,
            "sunrise": daily.get("sunrise", [None])[0],
            "sunset": daily.get("sunset", [None])[0],
            "updated": time.time(),
            "error": None,
        }
        with self._lock:
            self._data = data
        self._last_ok = time.time()
        self._last_try = time.time()
        self.work_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.cache_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.cache_path)
        return True

    def get(self) -> dict:
        with self._lock:
            data = dict(self._data)
            if data.get("days"):
                data["days"] = [dict(d) for d in data["days"]]
        if data.get("temp") is not None:
            age = time.time() - float(data.get("updated") or 0)
            if age > max(900, int(self.cfg.get("refresh_minutes", 10)) * 60 * 3):
                data["stale"] = True
            if data.get("error"):
                data["stale"] = True
        return data
