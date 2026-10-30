#!/usr/bin/env python3
"""Airband ATIS/ASOS/AWOS carrier search over a nightscan run (Survey, 2026-10-29).

Written and selftested BEFORE the 10-29 BBG1 night's data was read; the criteria below are the pre-registration sent to the
lead (docs/design/airband-voice-weather-survey-plan.md section 4, adapted).

Per raw capture (nightscan raw/cNNNN_tII.u8, 2^21 samples at 2.048 MS/s -> one Hann FFT, ~0.98 Hz bins), for each assigned
channel inside the tune's span:
  line   = the peak bin within +-WIN Hz of nominal (20 ppm per 47 CFR 87.133 at 135 MHz is 2.7 kHz; WIN adds the receiver's
           own scale and tune offset), as dB over the median of an annulus 4-12 kHz from nominal (no adjacent channel: 25 kHz);
  AM tell = mean power 300-3000 Hz either side of the line, each in dB over the annulus MEAN (a voice sideband pair).
A channel is OBSERVED iff over the night:
  (a) line >= +15 dB in a capture  (noise extreme for ~7,200 bins is ~+11.1 dB over the MEDIAN: ln(7200)/ln 2; P(false) ~2e-6),
  (b) (a) holds in >= 50 % of raw cycles,
  (c) the line offset's cycle-to-cycle sd < 50 Hz over the (a) captures,
  (d) in >= 1 (a) capture BOTH sidebands are >= +3 dB over the floor and within 3 dB of each other,
  and the night is VOID unless the control (ATSC ch22 pilot, 518.309440559 MHz) shows >= +20 dB in >= 95 % of cycles.
Otherwise NOT OBSERVED, reported with its bound: the night's maximum line dB for that channel.
usage: airbandcarriers.py RUNDIR   |   airbandcarriers.py --selftest"""
import json, os, sys
import numpy as np

CHANNELS = {"LOT": 118.525e6, "IGQ": 119.275e6, "JOT": 119.975e6, "GYY": 120.625e6, "PWK": 124.200e6, "DPA": 124.800e6,
            "ARR": 125.850e6, "ENW": 127.175e6, "UGN": 132.400e6, "MDW": 132.750e6, "ORD": 135.400e6}
CTRL_HZ = 518_309_440.559
WIN, ANN = 3500.0, (4000.0, 12000.0)
LINE_DB, FRAC, SD_HZ, SB_DB, SB_SYM, CTRL_DB, CTRL_FRAC = 15.0, 0.5, 50.0, 3.0, 3.0, 20.0, 0.95


def from_u8(u):
    a = u.astype(np.float32)
    return ((a[0::2] - 127.5) + 1j * (a[1::2] - 127.5)).astype(np.complex64) / 127.5


def spectrum(x, fs):
    w = np.hanning(x.size).astype(np.float32)
    P = np.abs(np.fft.fftshift(np.fft.fft(x * w))) ** 2
    f = np.fft.fftshift(np.fft.fftfreq(x.size, 1.0 / fs))
    return f, P


def measure(f, P, fc, nominal, win=WIN):
    """Line and AM-tell numbers for one channel in one capture. f is baseband (Hz), fc the realised tune."""
    off = nominal - fc
    if abs(off) + ANN[1] > 0.45 * (f[-1] - f[0]): return None
    d = f - off
    w = np.abs(d) <= win; ann = (np.abs(d) >= ANN[0]) & (np.abs(d) <= ANN[1])
    k = np.flatnonzero(w)[np.argmax(P[w])]
    med = float(np.median(P[ann])); mean = float(np.mean(P[ann]))
    line_db = 10 * np.log10(P[k] / med)
    df = f - f[k]
    lo = (df <= -300) & (df >= -3000); hi = (df >= 300) & (df <= 3000)
    sb_lo = 10 * np.log10(np.mean(P[lo]) / mean); sb_hi = 10 * np.log10(np.mean(P[hi]) / mean)
    return {"line_db": float(line_db), "off_hz": float(f[k] - off), "sb_lo_db": float(sb_lo), "sb_hi_db": float(sb_hi)}


def judge(rows):
    """rows: per-capture measure() dicts for ONE channel over the night (None entries = not in span)."""
    rows = [r for r in rows if r]
    if not rows: return {"n": 0, "verdict": "NOT IN SPAN"}
    hit = [r for r in rows if r["line_db"] >= LINE_DB]
    frac = len(hit) / len(rows)
    sd = float(np.std([r["off_hz"] for r in hit])) if len(hit) > 1 else float("nan")
    am = any(r["sb_lo_db"] >= SB_DB and r["sb_hi_db"] >= SB_DB and abs(r["sb_lo_db"] - r["sb_hi_db"]) <= SB_SYM for r in hit)
    obs = bool(hit) and frac >= FRAC and (len(hit) < 2 or sd < SD_HZ) and am
    return {"n": len(rows), "n_line": len(hit), "frac": round(frac, 3), "off_sd_hz": None if np.isnan(sd) else round(sd, 1),
            "am_tell": bool(am), "max_line_db": round(max(r["line_db"] for r in rows), 2),
            "median_line_db": round(float(np.median([r["line_db"] for r in rows])), 2),
            "median_off_hz": round(float(np.median([r["off_hz"] for r in hit])), 1) if hit else None,
            "verdict": "OBSERVED" if obs else "NOT OBSERVED"}


def run(d):
    recs = [json.loads(l) for l in open(os.path.join(d, "scan.jsonl"))]
    caps = [r for r in recs if r.get("kind") == "cap" and r.get("raw")]
    per = {k: [] for k in CHANNELS}; ctrl = []
    for r in caps:
        x = from_u8(np.fromfile(os.path.join(d, r["raw"]), np.uint8)); f, P = spectrum(x, r["rate_hz"]); fc = r["fc_hz"]
        if abs(CTRL_HZ - fc) < 1.0e6:
            m = measure(f, P, fc, CTRL_HZ, win=5000.0); ctrl.append(m["line_db"] if m else -99.0); continue
        for k, nom in CHANNELS.items():
            m = measure(f, P, fc, nom)
            if m: per[k].append(dict(m, cyc=r["cyc"], gain=r.get("gain_db"), clip=r.get("clip_frac")))
    cfrac = float(np.mean(np.array(ctrl) >= CTRL_DB)) if ctrl else 0.0
    out = {"run": d, "raw_captures": len(caps), "control": {"n": len(ctrl), "frac_alive": round(cfrac, 3),
           "median_db": round(float(np.median(ctrl)), 1) if ctrl else None, "VOID": cfrac < CTRL_FRAC},
           "channels": {k: judge(v) for k, v in per.items()}}
    print(json.dumps(out, indent=1))


def selftest():
    fs, n = 2.048e6, 1 << 21; rng = np.random.default_rng(3); t = np.arange(n) / fs; fc = 124.5e6
    noise = lambda: ((rng.normal(size=n) + 1j * rng.normal(size=n)) * 0.05).astype(np.complex64)
    def am(nom, off, a, m):     # carrier + voice-like AM: band-limited noise 300-3000 Hz modulating the amplitude
        v = np.fft.irfft(np.where((np.fft.rfftfreq(n, 1 / fs) > 300) & (np.fft.rfftfreq(n, 1 / fs) < 3000), rng.normal(size=n // 2 + 1) + 1j * rng.normal(size=n // 2 + 1), 0), n)
        v = v / np.std(v) * m
        return (a * (1 + v) * np.exp(2j * np.pi * (nom - fc + off) * t)).astype(np.complex64)
    def fmtone(nom, off, a):    # an FM-intermod-like line: wideband FM, no symmetric 300-3000 Hz AM pair at the carrier
        ph = 2 * np.pi * (nom - fc + off) * t + 40 * np.sin(2 * np.pi * 9.0 * t)
        return (a * np.exp(1j * ph)).astype(np.complex64)
    f = None
    # 1: DPA present with AM over 6 cycles, PWK absent -> DPA OBSERVED, PWK NOT
    rowsD, rowsP = [], []
    for c in range(6):
        x = noise() + am(124.8e6, 1234.0 + rng.normal() * 5, 0.02, 0.4)
        f, P = spectrum(x, fs); rowsD.append(measure(f, P, fc, 124.8e6)); rowsP.append(measure(f, P, fc, 124.2e6))
    jD, jP = judge(rowsD), judge(rowsP)
    assert jD["verdict"] == "OBSERVED" and abs(jD["median_off_hz"] - 1234) < 20, jD
    assert jP["verdict"] == "NOT OBSERVED" and jP["max_line_db"] < LINE_DB, jP
    # 2: a strong unmodulated CW line at DPA (a comb line / spur) must FAIL the AM tell
    rowsC = []
    for c in range(6):
        x = noise() + (0.02 * np.exp(2j * np.pi * (124.8e6 - fc + 800.0) * t)).astype(np.complex64)
        f, P = spectrum(x, fs); rowsC.append(measure(f, P, fc, 124.8e6))
    jC = judge(rowsC); assert jC["n_line"] == 6 and not jC["am_tell"] and jC["verdict"] == "NOT OBSERVED", jC
    # 3: an FM-like line must FAIL as well (its line is spread; either no line or no symmetric AM pair)
    rowsF = []
    for c in range(6):
        x = noise() + fmtone(124.8e6, -500.0, 0.05)
        f, P = spectrum(x, fs); rowsF.append(measure(f, P, fc, 124.8e6))
    jF = judge(rowsF); assert jF["verdict"] == "NOT OBSERVED", jF
    # 4: a channel outside the span is skipped, not judged
    assert measure(f, P, fc, 135.4e6) is None
    print(f"selftest OK -- AM carrier observed (line {jD['median_line_db']} dB, off {jD['median_off_hz']} Hz), "
          f"empty channel not (max {jP['max_line_db']} dB), CW spur fails the AM tell (line {jC['median_line_db']} dB), "
          f"FM-like line fails ({jF['verdict']}), out-of-span channel skipped")


if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest()
    else: run(sys.argv[1])
