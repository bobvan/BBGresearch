#!/usr/bin/env python3
"""Pre-read AMENDMENT-1 helper for noaapauses.py (sha 490331ca...), from Caleb's review. Read-only: it imports the FROZEN block scorer.

Why: real speech's segment-to-segment density variation (a dense temperature roundup, a sparse station ID) makes the 50 ms
clean-block autocorrelation broadly positive out to minutes, which can mimic a cycle at a broad lag. A verbatim loop repeats sample
for sample, so it makes a SHARP peak; slow modulation makes broad shoulders.
READ RULE: P2 is CYCLE-PREDICTABLE only if, on the clean-block sequence with a 10 s moving mean subtracted (high-pass):
  (a) r_hp(L) >= 0.30 at the lag L in [60 s, 20 min] that maximises r_hp, and
  (b) r_hp(L) - median(r_hp over L-30..L-10 s and L+10..L+30 s) >= 0.15,
  and likewise at 2L when 2L <= record/2 (r_hp(2L) >= 0.20 and its excess >= 0.15).
Otherwise NOT SHOWN, whatever the frozen tool's own P2 prints.
usage: noaa_amend1.py HOST:PATH.u8   |   noaa_amend1.py --selftest"""
import sys, os, json, subprocess
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import noaapauses as npz                                     # the frozen copy beside this file

HP_S, PEAK_EX, LO_S, HI_S = 10.0, 0.15, 10.0, 30.0


def amended(clean, blk=npz.BLK_S):
    x = clean.astype(float); w = int(HP_S / blk)
    x = x - np.convolve(x, np.ones(w) / w, "same"); N = len(x)
    F = np.fft.rfft(x, 2 * N); ac = np.fft.irfft(np.abs(F) ** 2)[:N]; ac = ac / ac[0] if ac[0] > 0 else ac
    bps = int(round(1 / blk)); lo, hi = 60 * bps, min(1200 * bps, N // 2)
    if hi <= lo: return {"verdict": "NOT SHOWN (record too short)"}
    lags = np.arange(lo, hi); L = int(lags[np.argmax(ac[lags])]); rL = float(ac[L])
    def excess(L0):
        sh = np.r_[np.arange(L0 - int(HI_S * bps), L0 - int(LO_S * bps)), np.arange(L0 + int(LO_S * bps), L0 + int(HI_S * bps))]
        sh = sh[(sh > 0) & (sh < N)]; return float(ac[L0] - np.median(ac[sh]))
    eL = excess(L); ok = rL >= npz.P2_R and eL >= PEAK_EX; out = {"lag_s": round(L * blk, 2), "r_hp": round(rL, 3), "excess": round(eL, 3)}
    if 2 * L <= N // 2:
        r2 = float(ac[2 * L]); e2 = excess(2 * L); out.update(r_hp_2L=round(r2, 3), excess_2L=round(e2, 3)); ok = ok and r2 >= npz.P2_R2 and e2 >= PEAK_EX
    out["verdict"] = "CYCLE-PREDICTABLE" if ok else "NOT SHOWN"; return out


def clean_seq_from_stream(spec, fs=npz.FS_IN, fc=162.475e6, ch=162.425e6):
    cf, aud, fpk = npz.stream(spec, fs, fc, ch); return cf >= npz.CF_THR


def selftest():
    fs = npz.FS_IN / npz.DEC; rng = np.random.default_rng(11)
    def pattern(seconds, slow):
        n = int(seconds * fs); speech = np.ones(n, bool); pos = 0; nxt = rng.integers(5, 13); seg_end = 0; dense = True
        while pos < n:
            if slow and pos >= seg_end:                    # segments of 20-90 s alternating dense / sparse speech
                seg_end = pos + int(rng.uniform(20, 90) * fs); dense = not dense
            pos += int(rng.uniform(0.25, 0.6) * fs)
            g = int((rng.uniform(0.15, 0.4) if dense else rng.uniform(0.5, 1.2)) * fs); nxt -= 1
            if nxt <= 0: g = int(rng.uniform(0.9, 1.4) * fs); nxt = rng.integers(5, 13)
            speech[pos:pos + g] = False; pos += g
        return speech[:n]
    def clean_of(speech):                                  # the frozen scorer on synthetic NBFM, as in noaapauses' own selftest
        n = len(speech); t = np.arange(n) / fs
        v = np.convolve(rng.normal(size=n), np.ones(5) / 5, "same"); v /= np.std(v)
        ph = 2 * np.pi * np.cumsum(np.where(speech, 2500.0 * v, 0.0)) / fs
        z = (np.exp(1j * (ph + 2 * np.pi * 37.0 * t)) + 0.03 * (rng.normal(size=n) + 1j * rng.normal(size=n))).astype(np.complex64)
        cf, aud, fpk = npz.block_metrics(z, fs); return cf, aud, fpk
    one = pattern(150, True); loop = np.tile(one, 12)[:int(30 * 60 * fs)]
    ctrl = pattern(30 * 60, True)
    res = {}
    for name, sp in (("verbatim 150 s loop, slow density", loop), ("non-repeating, slow density", ctrl)):
        cf, aud, fpk = clean_of(sp); frozen = npz.judge(cf, aud, fpk)["P2"]; am = amended(cf >= npz.CF_THR)
        res[name] = (frozen, am); print(f"  {name:36s} frozen P2 {frozen}\n  {'':36s} amended  {am}")
    assert res["verbatim 150 s loop, slow density"][1]["verdict"] == "CYCLE-PREDICTABLE", res
    assert abs(res["verbatim 150 s loop, slow density"][1]["lag_s"] - 150) <= 3, res
    assert res["non-repeating, slow density"][1]["verdict"] == "NOT SHOWN", res
    print("selftest OK -- the amended read passes a verbatim loop and rejects slow density modulation")


if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    print(json.dumps(amended(clean_seq_from_stream(sys.argv[1])), indent=1))
