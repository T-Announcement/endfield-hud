"""Validate WASAPI loopback capture with a 440 Hz test tone."""
import math
import struct
import time
import wave
import winsound

import numpy as np
import soundcard as sc

speaker = sc.default_speaker()
print("default speaker:", speaker.name, "| id:", speaker.id, "| channels:", speaker.channels)
print("loopback mics:")
for m in sc.all_microphones(include_loopback=True):
    print("  ", m.name, "| loopback:", getattr(m, "isloopback", "?"), "| id:", m.id)

path = "work/audio_test_tone.wav"
sr = 48000
seconds = 3.0
with wave.open(path, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    frames = bytearray()
    for i in range(int(sr * seconds)):
        v = int(0.25 * 32767 * math.sin(2 * math.pi * 440 * i / sr))
        frames += struct.pack("<h", v)
    w.writeframes(bytes(frames))

mic = sc.get_microphone(id=str(speaker.id), include_loopback=True)
print("capture device:", mic.name)
winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
time.sleep(0.3)
chunks = []
with mic.recorder(samplerate=sr, channels=2, blocksize=2048) as rec:
    for _ in range(50):
        chunks.append(rec.record(numframes=2048))
winsound.PlaySound(None, winsound.SND_PURGE)

data = np.concatenate(chunks, axis=0)
mono = data.mean(axis=1)
print("captured", mono.shape, "peak", float(np.max(np.abs(mono))), "rms", float(np.sqrt(np.mean(mono ** 2))))
spec = np.abs(np.fft.rfft(mono * np.hanning(len(mono))))
freqs = np.fft.rfftfreq(len(mono), 1 / sr)
top = np.argsort(spec)[-8:][::-1]
for i in top:
    print("  peak %.1f Hz  %.1f dB" % (freqs[i], 20 * math.log10(spec[i] + 1e-9)))
