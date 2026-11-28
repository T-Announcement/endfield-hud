"""WASAPI loopback capture + FFT, rendered as log-spaced spectrum bands."""
from __future__ import annotations

import threading
import time
import warnings

import numpy as np

try:  # soundcard already emits a warning on every device reset; keep the log clean
    from soundcard import SoundcardRuntimeWarning
    warnings.filterwarnings("ignore", category=SoundcardRuntimeWarning)
except Exception:
    warnings.filterwarnings("ignore")


class AudioAnalyzer:
    def __init__(self, cfg: dict):
        opts = cfg.get("audio", {})
        self.enabled = bool(opts.get("enabled", True))
        self.num_bands = int(opts.get("bands", 40))
        self.wave_points = int(opts.get("wave_points", 64))
        self.samplerate = int(opts.get("samplerate", 48000))
        self.block = 4096
        self.freq_low = 60.0
        self.freq_high = 16000.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._ok = False
        self._device = "SYSTEM OUTPUT"
        self._error = None
        self._bands = [0.0] * self.num_bands
        self._band_peak = [-35.0] * self.num_bands
        self._wave = [0.0] * self.wave_points
        self._level = 0.0
        self._fps = 0.0
        self._frames = 0
        self._last_frame_ts = 0.0
        self._range_cache: dict[int, list[tuple[int, int]]] = {}
        self._band_centers: list[float] = []
        self._edges = self._ranges(self.block)

    def _edges_for(self, n_fft: int) -> np.ndarray:
        return np.geomspace(self.freq_low, min(self.freq_high, self.samplerate / 2 - 100), self.num_bands + 1)

    def _ranges(self, n_fft: int) -> list[tuple[int, int]]:
        cached = self._range_cache.get(n_fft)
        if cached is not None:
            return cached
        freqs = np.fft.rfftfreq(n_fft, 1.0 / self.samplerate)
        edges = self._edges_for(n_fft)
        result = []
        centers = []
        for i in range(self.num_bands):
            lo, hi = edges[i], edges[i + 1]
            idx = np.where((freqs >= lo) & (freqs < hi))[0]
            if len(idx) == 0:
                idx = np.array([int(np.argmin(np.abs(freqs - (lo + hi) / 2)))])
            result.append((int(idx[0]), int(idx[-1]) + 1))
            centers.append(float((lo * hi) ** 0.5))
        self._range_cache[n_fft] = result
        if not self._band_centers:
            self._band_centers = centers
        return result

    def band_centers(self) -> list[float]:
        return list(self._band_centers)

    def start(self) -> None:
        if not self.enabled or (self._thread and self._thread.is_alive()):
            return
        self._thread = threading.Thread(target=self._run, name="audio", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                import soundcard as sc
                speaker = sc.default_speaker()
                if speaker is None:
                    raise RuntimeError("no default speaker")
                mic = sc.get_microphone(id=str(speaker.id), include_loopback=True)
                if mic is None:
                    raise RuntimeError("no loopback capture device")
                self._device = str(speaker.name)
                with mic.recorder(samplerate=self.samplerate, channels=2, blocksize=self.block) as rec:
                    self._ok = True
                    self._error = None
                    while not self._stop.is_set():
                        data = rec.record(numframes=self.block)
                        self._process(data)
            except Exception as exc:  # noqa: BLE001 - device may vanish / switch
                with self._lock:
                    self._ok = False
                    self._error = f"{type(exc).__name__}: {exc}"
                self._stop.wait(3.0)

    def _process(self, data) -> None:
        if data is None:
            return
        mono = np.asarray(data, dtype=np.float32)
        if mono.ndim > 1:
            mono = mono.mean(axis=1)
        if mono.size < 64:
            return

        rms = float(np.sqrt(np.mean(mono ** 2)))
        if rms < 0.0008:
            # Idle silence: skip the expensive FFT and just decay the display.
            with self._lock:
                self._bands = [value * 0.86 for value in self._bands]
                self._wave = [value * 0.80 for value in self._wave]
                self._level *= 0.90
                self._frames += 1
                now = time.time()
                if now - self._last_frame_ts >= 1.0:
                    self._fps = self._frames / max(1e-6, now - self._last_frame_ts)
                    self._frames = 0
                    self._last_frame_ts = now
                self._ok = True
            return

        window = np.hanning(mono.size)
        spectrum = np.abs(np.fft.rfft(mono * window)) / max(1e-9, float(window.sum()) / 2.0)
        ranges = self._ranges(mono.size)
        centers = self._band_centers
        bands = []
        for i, (lo, hi) in enumerate(ranges):
            power = float(np.mean(spectrum[lo:hi]))
            db = 20.0 * np.log10(power + 1e-9)
            # Pink-ish tilt: high bands are naturally much quieter in music.
            db += 3.0 * np.log2(max(centers[i], self.freq_low) / 1000.0)
            peak = self._band_peak[i]
            if db > peak:
                peak = db
            else:
                peak = max(-58.0, peak - 0.55)
            self._band_peak[i] = peak
            if db < -62.0 or peak < -48.0:
                value = 0.0
            else:
                value = float(np.clip((db + 68.0) / max(12.0, peak + 68.0), 0.0, 1.0) ** 0.82)
            bands.append(value)

        rms = float(np.sqrt(np.mean(mono ** 2)))
        level = float(np.clip(rms, 0.0, 1.0))
        if rms < 0.0015:
            wave = [0.0] * self.wave_points
        else:
            step = max(1, len(mono) // self.wave_points)
            raw = [float(mono[i * step:(i + 1) * step].mean()) for i in range(self.wave_points)]
            peak = max(0.02, float(np.percentile(np.abs(mono), 99)))
            wave = [float(np.clip(v / peak, -1.0, 1.0)) for v in raw]

        with self._lock:
            smooth = []
            for old, new in zip(self._bands, bands):
                if new > old:
                    value = old + (new - old) * 0.65
                else:
                    value = old * 0.82 + new * 0.18
                smooth.append(float(np.clip(value, 0.0, 1.0)))
            self._bands = smooth
            self._wave = wave
            self._level = max(level, self._level * 0.90)
            self._frames += 1
            now = time.time()
            if now - self._last_frame_ts >= 1.0:
                self._fps = self._frames / max(1e-6, now - self._last_frame_ts)
                self._frames = 0
                self._last_frame_ts = now
            self._ok = True

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "ok": self._ok,
                "enabled": self.enabled,
                "device": self._device,
                "error": self._error,
                "bands": list(self._bands),
                "wave": list(self._wave),
                "level": round(float(self._level), 3),
                "rate": round(float(self._fps), 1),
            }
