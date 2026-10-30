#!/usr/bin/env python3
"""Airband ATIS/ASOS/AWOS carrier search, v2 (Survey, 2026-10-29): v1's criteria (a)-(c) unchanged, its AM test (d)
REPLACED by a coherent sideband statistic that has power at the carrier levels actually seen.

WHY v2. v1's (d) asked each 300-3000 Hz sideband to sit >= +3 dB over the floor PER BIN. Voice AM at m ~ 0.3 puts
~ -51 dB (re the carrier) into each 1 Hz sideband bin, so (d) needed a carrier >~ +54 dB over the floor and could never fire
on the +18..+32 dB lines of the 10-29 night (v1's own result; NOTES/airband-20261029/RESULT.md). Written, selftested and
hashed BEFORE any airband channel of the dipole run is read.

(d') COHERENT AM STATISTIC. For s = A(1 + m(t)) e^{j phi} with m real, S(fc+f) = A e^{j phi} M(f) and S(fc-f) = A e^{j phi} M(f)*,
so q(f) = X(fc+f) X(fc-f) conj(X(fc))^2 / |X(fc)|^2 is REAL and POSITIVE (|M|^2 times carrier phase cancelled). Narrowband FM/PM
gives a sign-flipped lower sideband, so q < 0. Noise, a CW spur and any floor SLOPE give q of zero mean, because the bins are
independent; that kills v1's post-hoc slope systematic. Per capture Z_c = sum Re q / sqrt(sum |q|^2 / 2) over 300-3000 Hz;
over the night Z = sum Z_c / sqrt(n_c) on the (a) captures, so it accumulates with integration.
  (d') AM   iff Z >= +4;   FM-like iff Z <= -4;   otherwise modulation UNDETERMINED (and the channel is not OBSERVED).
  POWER (selftest, m = 0.3): Z ~ 2.5 at a +25 dB carrier over 45 x 1 s; Z scales ~linearly in carrier power and as
  sqrt(total capture seconds), so 45 x 1 s decides AM above ~ +27 dB and 90 x 2 s above ~ +24 dB.
A channel is OBSERVED iff (a) line >= +15 dB, (b) in >= 50 % of raw cycles, (c) offset sd < 50 Hz, and (d') AM.
The night is VOID unless the ch22 control is >= +20 dB in >= 95 % of cycles.
usage: airbandcarriers2.py RUNDIR   |   airbandcarriers2.py --selftest"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from airbandcarriers import CHANNELS, CTRL_HZ, WIN, ANN, LINE_DB, FRAC, SD_HZ, CTRL_DB, CTRL_FRAC, from_u8

Z_AM = 4.0


def spectrum(x, fs):
    w = np.hanning(x.size).astype(np.float32)
    X = np.fft.fftshift(np.fft.fft(x * w))
    return np.fft.fftshift(np.fft.fftfreq(x.size, 1.0 / fs)), X


def measure(f, X, fc, nominal, win=WIN):
    off = nominal - fc
    if abs(off) + ANN[1] > 0.45 * (f[-1] - f[0]): return None
    P = np.abs(X) ** 2; d = f - off
    w = np.abs(d) <= win; ann = (np.abs(d) >= ANN[0]) & (np.abs(d) <= ANN[1])
    k = int(np.flatnonzero(w)[np.argmax(P[w])]); df = f[1] - f[0]
    j = np.arange(int(np.ceil(300 / df)), int(3000 / df) + 1)
    c = X[k]; q = X[k + j] * X[k - j] * np.conj(c) ** 2 / (np.abs(c) ** 2)
    zc = float(np.sum(q.real) / np.sqrt(np.sum(np.abs(q) ** 2) / 2.0))
    return {"line_db": float(10 * np.log10(P[k] / np.median(P[ann]))), "off_hz": float(f[k] - off), "z_cap": zc}


def judge(rows):
    rows = [r for r in rows if r]
    if not rows: return {"n": 0, "verdict": "NOT IN SPAN"}
    hit = [r for r in rows if r["line_db"] >= LINE_DB]; frac = len(hit) / len(rows)
    sd = float(np.std([r["off_hz"] for r in hit])) if len(hit) > 1 else float("nan")
    z = float(np.sum([r["z_cap"] for r in hit]) / np.sqrt(len(hit))) if hit else float("nan")
    mod = "AM" if z >= Z_AM else ("FM-like" if z <= -Z_AM else "UNDETERMINED")
    obs = bool(hit) and frac >= FRAC and (len(hit) < 2 or sd < SD_HZ) and mod == "AM"
    return {"n": len(rows), "n_line": len(hit), "frac": round(frac, 3), "off_sd_hz": None if np.isnan(sd) else round(sd, 1),
            "z_am": None if np.isnan(z) else round(z, 2), "modulation": mod,
            "max_line_db": round(max(r["line_db"] for r in rows), 2), "median_line_db": round(float(np.median([r["line_db"] for r in rows])), 2),
            "median_off_hz": round(float(np.median([r["off_hz"] for r in hit])), 1) if hit else None,
            "verdict": "OBSERVED" if obs else "NOT OBSERVED"}


def run(d):
    caps = [r for r in (json.loads(l) for l in open(os.path.join(d, "scan.jsonl"))) if r.get("kind") == "cap" and r.get("raw")]
    per = {k: [] for k in CHANNELS}; ctrl = []
    for r in caps:
        x = from_u8(np.fromfile(os.path.join(d, r["raw"]), np.uint8)); f, X = spectrum(x, r["rate_hz"]); fc = r["fc_hz"]
        if abs(CTRL_HZ - fc) < 1.0e6:
            m = measure(f, X, fc, CTRL_HZ, win=5000.0); ctrl.append(m["line_db"] if m else -99.0); continue
        for k, nom in CHANNELS.items():
            m = measure(f, X, fc, nom)
            if m: per[k].append(dict(m, cyc=r["cyc"]))
    cf = float(np.mean(np.array(ctrl) >= CTRL_DB)) if ctrl else 0.0
    print(json.dumps({"run": d, "raw_captures": len(caps),
                      "control": {"n": len(ctrl), "frac_alive": round(cf, 3), "median_db": round(float(np.median(ctrl)), 1) if ctrl else None, "VOID": cf < CTRL_FRAC},
                      "channels": {k: judge(v) for k, v in per.items()}}, indent=1))


def selftest(ncap=45):
    fs, n = 2.048e6, 1 << 21; rng = np.random.default_rng(7); t = np.arange(n) / fs; fc = 124.5e6; nom = 124.8e6
    fr = np.fft.rfftfreq(n, 1 / fs); band = (fr > 300) & (fr < 3000)
    def noise(slope=False):
        z = (rng.normal(size=n) + 1j * rng.normal(size=n)).astype(np.complex64)
        if slope:                                    # a floor sloped by ~6 dB across the band: v1's post-hoc systematic
            Z = np.fft.fft(z); Z *= np.sqrt(np.linspace(0.5, 2.0, n)); z = np.fft.ifft(Z).astype(np.complex64)
        return z
    def carrier_amp(line_db):                        # carrier amplitude that sits line_db over a unit floor in one Hann bin
        return np.sqrt(10 ** (line_db / 10) * np.sum(np.hanning(n) ** 2)) / np.sum(np.hanning(n))
    def voice():
        v = np.fft.irfft(np.where(band, rng.normal(size=fr.size) + 1j * rng.normal(size=fr.size), 0), n); return v / np.std(v)
    def am(line_db, m=0.3, off=700.0):
        return (carrier_amp(line_db) * (1 + m * voice()) * np.exp(2j * np.pi * (nom - fc + off) * t)).astype(np.complex64)
    def fm(line_db, beta=0.3, off=700.0):            # narrowband FM by the same voice: sign-flipped lower sideband
        ph = 2 * np.pi * (nom - fc + off) * t + beta * voice()
        return (carrier_amp(line_db) * np.exp(1j * ph)).astype(np.complex64)
    def cw(line_db, off=700.0):
        return (carrier_amp(line_db) * np.exp(2j * np.pi * (nom - fc + off) * t)).astype(np.complex64)
    def night(gen, nc=ncap, slope=False):
        rows = []
        for _ in range(nc):
            f, X = spectrum(noise(slope) + gen(), fs); rows.append(measure(f, X, fc, nom))
        return judge(rows)
    res = {"AM 30 dB": night(lambda: am(30.0)), "AM 25 dB": night(lambda: am(25.0)), "AM 18 dB": night(lambda: am(18.0)),
           "FM 30 dB": night(lambda: fm(30.0)), "CW 30 dB": night(lambda: cw(30.0)),
           "CW 30 dB, sloped floor": night(lambda: cw(30.0), slope=True), "noise": night(lambda: np.zeros(n, np.complex64))}
    for k, v in res.items(): print(f"  {k:24s} line {v['median_line_db']:6.1f} dB  z {v['z_am']}  {v['modulation']:12s} {v['verdict']}")
    # POWER, stated not hidden (the v1 lesson): z grows ~linearly with carrier power and with sqrt(total capture seconds).
    # At m = 0.3 and 45 x 1 s, z ~ 2.5 at 25 dB, so the 45 x 1 s limit is ~ +27 dB; below it the verdict is UNDETERMINED, never AM.
    assert res["AM 30 dB"]["verdict"] == "OBSERVED" and res["AM 30 dB"]["modulation"] == "AM", res["AM 30 dB"]
    assert res["AM 25 dB"]["z_am"] > 1.0, res["AM 25 dB"]                      # the signal is there, just below the bar
    assert res["AM 18 dB"]["modulation"] != "FM-like" and res["AM 18 dB"]["verdict"] == "NOT OBSERVED", res["AM 18 dB"]
    assert res["FM 30 dB"]["modulation"] == "FM-like" and res["FM 30 dB"]["verdict"] == "NOT OBSERVED", res["FM 30 dB"]
    for k in ("CW 30 dB", "CW 30 dB, sloped floor"):
        assert abs(res[k]["z_am"]) < Z_AM and res[k]["verdict"] == "NOT OBSERVED", (k, res[k])
    assert res["noise"]["verdict"] == "NOT OBSERVED", res["noise"]
    print("selftest OK -- AM 30 dB observed; 25 dB below the bar (z>1); 18 dB undetermined; FM flagged FM-like; CW and a 6 dB floor slope undetermined; noise not observed")


if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest()
    else: run(sys.argv[1])
