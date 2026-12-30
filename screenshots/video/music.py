# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=2,<3"]
# ///
"""Light background music, made from plain math. No samples, so no licence questions.
usage: uv run music.py OUT.wav TOTAL_SECONDS [section starts, comma separated]"""
import sys, wave
import numpy as np
out, total = sys.argv[1], float(sys.argv[2])
marks = [float(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else []
SR, BPM = 48000, 100
beat = 60 / BPM
n = int(total * SR)
L, R = np.zeros(n + SR * 4), np.zeros(n + SR * 4)
rng = np.random.default_rng(7)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)

def add(sig, at, gain, pan=0.0):
    i = int(at * SR)
    if i >= n: return
    sig = sig[: len(L) - i]
    L[i:i + len(sig)] += sig * gain * np.sqrt((1 - pan) / 2)
    R[i:i + len(sig)] += sig * gain * np.sqrt((1 + pan) / 2)

def pad(m, dur):
    t = np.arange(int((dur + 1.2) * SR)) / SR
    env = np.minimum(t / .9, 1) * np.clip((dur + 1.2 - t) / 1.2, 0, 1)
    s = sum(np.sin(2 * np.pi * hz(m) * d * t + p) for d, p in ((1, 0), (1.004, 1), (.996, 2)))
    return (s + .25 * np.sin(4 * np.pi * hz(m) * t)) * env / 3

def pluck(m, dur=1.1):
    t = np.arange(int(dur * SR)) / SR
    f = hz(m)
    s = np.sin(2*np.pi*f*t) * np.exp(-4*t) + .35*np.sin(4*np.pi*f*t)*np.exp(-7*t) + .12*np.sin(6*np.pi*f*t)*np.exp(-11*t)
    return s * np.minimum(t / .004, 1) * np.clip((dur - t) / .1, 0, 1)

def kick():
    t = np.arange(int(.28 * SR)) / SR
    return np.sin(2*np.pi*(48*t + 5*(1 - np.exp(-28*t)))) * np.exp(-13*t) * np.minimum(t / .003, 1)

def hat():
    t = np.arange(int(.06 * SR)) / SR
    x = rng.standard_normal(len(t))
    return np.diff(x, prepend=0) * np.exp(-75*t)

# D  A/C#  Bm7  G : bright, calm
CH = [(38, [62, 66, 69, 73]), (37, [61, 64, 69, 73]), (35, [62, 66, 69, 71]), (43, [59, 62, 67, 71])]
PAT = [0, 2, 1, 3, 2, 1, 3, 2]
bar = 4 * beat
for b in range(int(total / bar) + 1):
    root, notes = CH[b % 4]
    t0 = b * bar
    for m in notes[:3]: add(pad(m, bar), t0, .085, (m % 5 - 2) * .2)
    add(pad(root, bar), t0, .16)
    if b >= 1:
        for k in range(8):
            v = .15 * (1 if k % 2 == 0 else .7)
            s = pluck(notes[PAT[k]] + (12 if (b // 4) % 2 and k in (3, 6) else 0))
            add(s, t0 + k * beat / 2, v, .35 * (-1) ** k)
            add(s, t0 + k * beat / 2 + beat * .75, v * .28, -.6 * (-1) ** k)
    if b >= 2 and t0 + bar < total - 4:
        for k in range(4): add(kick(), t0 + k * beat, .26 if k % 2 == 0 else .16)
        for k in range(4): add(hat(), t0 + (k + .5) * beat, .022, .2)
# a soft rising tone leads into each section card
for m in marks:
    d = .55; t = np.arange(int(d * SR)) / SR
    x = np.convolve(rng.standard_normal(len(t)), np.ones(24) / 24, "same") * (t / d) ** 2
    add(x, max(0, m - d), .16)
    for i, k in enumerate((74, 81)): add(pluck(k, 1.6), m + i * .06, .13, .3 * (-1) ** i)
y = np.stack([L[:n], R[:n]], 1)
f = np.fft.rfft(y, axis=0); fr = np.fft.rfftfreq(n, 1 / SR)
y = np.fft.irfft(f / (1 + (fr / 7500) ** 4)[:, None] * (fr > 32)[:, None], n, axis=0)
t = np.arange(n) / SR
y *= (np.minimum(t / .8, 1) * np.clip((total - t) / 3.0, 0, 1))[:, None]
y = np.tanh(y / np.abs(y).max() * 1.1) * .7
w = wave.open(out, "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((y * 32767).astype("<i2").tobytes()); w.close()
