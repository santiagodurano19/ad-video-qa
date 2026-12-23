#!/usr/bin/env python3
"""Map the beats of a music track, so cuts can land on them.

    python tools/beats.py track.mp3
    python tools/beats.py track.mp3 --json beats.json --bpm 110

Everything runs locally with ffmpeg and numpy. It finds the attacks (spectral flux), the
tempo (autocorrelation, refined with a line through the real peaks) and a 4/4 bar grid.
"grid error" says how far the real peaks fall from that grid. Over 20 ms, check by ear or
force the tempo with --bpm."""
import argparse
import json
import subprocess
import sys

import numpy as np

SR, HOP, WIN = 22050, 256, 1024
DT = HOP / SR
LATENCY = 0.035  # the flux peak arrives before the audible attack; measured with synthetic clicks


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def onset_envelope(x):
    n = 1 + max(0, (len(x) - WIN) // HOP)
    idx = np.arange(WIN)[None, :] + HOP * np.arange(n)[:, None]
    mag = np.log1p(100 * np.abs(np.fft.rfft(x[idx] * np.hanning(WIN), axis=1)))
    flux = np.maximum(0, np.diff(mag, axis=0, prepend=mag[:1]))
    low = np.fft.rfftfreq(WIN, 1 / SR) < 160
    norm = lambda v: v / (np.percentile(v, 99) + 1e-9)
    total, bass = norm(flux.sum(axis=1)), norm(flux[:, low].sum(axis=1))
    return 0.6 * total + 0.4 * bass, bass


def fine_peak(v, i):
    if 0 < i < len(v) - 1:
        a, b, c = v[i - 1], v[i], v[i + 1]
        d = a - 2 * b + c
        if d < 0:
            return i + 0.5 * (a - c) / d
    return float(i)


def analyze(x, bpm=None):
    env, bass = onset_envelope(x)
    if bpm:
        lag = 60 / bpm / DT
    else:
        e = env - env.mean()
        ac = np.correlate(e, e, mode="full")[len(e) - 1:]
        lo, hi = int(60 / 180 / DT), min(len(ac) - 2, int(1 / DT))
        lag = fine_peak(ac, lo + int(np.argmax(ac[lo:hi])))

    count = int(len(env) / lag)
    phases = np.linspace(0, lag, int(np.ceil(lag)), endpoint=False)
    score = [sum(env[min(len(env) - 1, int(round(p + k * lag)))] for k in range(count)) for p in phases]
    phase = phases[int(np.argmax(score))]

    span, ks, peaks = int(0.04 / DT), [], []
    for k in range(count + 1):
        c = int(round(phase + k * lag))
        a, b = max(0, c - span), min(len(env), c + span + 1)
        if b - a >= 3:
            m = a + int(np.argmax(env[a:b]))
            if env[m] > 0.25:
                ks.append(k)
                peaks.append(fine_peak(env, m))
    ks, peaks = np.array(ks), np.array(peaks)
    if len(peaks) >= 8 and not bpm:
        slope, start = np.polyfit(ks, peaks, 1)
        res = peaks - (slope * ks + start)
        ok = np.abs(res) < 2.5 * (res.std() + 1e-9)
        lag, phase = np.polyfit(ks[ok], peaks[ok], 1)

    period, t0 = lag * DT, phase * DT + LATENCY
    while t0 - period >= -0.01:
        t0 -= period
    beats = [round(max(0.0, t0 + k * period), 4) for k in range(int((len(x) / SR - t0) / period) + 1)]
    at = lambda t: min(len(bass) - 1, max(0, int((t - LATENCY) / DT)))
    downbeat = int(np.argmax([sum(bass[at(t)] for t in beats[o::4]) for o in range(4)]))
    error = float(np.std((peaks - (phase + ks * lag)) * DT * 1000)) if len(peaks) else None
    return {"duration": round(len(x) / SR, 3), "bpm": round(60 / period, 2),
            "grid_error_ms": None if error is None else round(error, 1),
            "beats": beats, "bars": beats[downbeat::4]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--json", metavar="FILE")
    a = ap.parse_args()
    r = analyze(load(a.audio), a.bpm)
    print(f"{a.audio}: {r['duration']:.1f}s, {r['bpm']} BPM, {len(r['beats'])} beats, {len(r['bars'])} bars, "
          f"grid error {r['grid_error_ms']} ms")
    print("  first bars: " + ", ".join(f"{t:.2f}s" for t in r["bars"][:6]))
    if a.json:
        with open(a.json, "w") as f:
            json.dump(r, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
