#!/usr/bin/env python3
"""NOAA Weather Radio: where does the carrier come back, and do the long pauses follow the broadcast cycle? (Survey, 2026-11-04)

Written and frozen BEFORE its capture, on Bob's model (2026-11-04). The NBFM carrier is clean only where the speech pauses: between
words (~hundreds of ms), and longer between sentences and between components of the station's broadcast cycle (station ID,
temperature roundup, forecasts, marine observations; NWS Chicago, weather.gov/lot/KWO39). The 2026-09-12 page found "no useful
periodicity" only at lags < 5 min inside 5-minute records, so cycle-level predictability is untested.

INPUT  one continuous RTL-SDR record, u8 IQ at 240 kS/s centred on 162.475 MHz (all seven NOAA channels within +-120 kHz).
       It is streamed from the capture host (ssh cat), never written on the analysis host. The analysed channel is 162.425 MHz
       (KZZ-81 Lockport, a SINGLE transmitter; four of the seven frequencies are shared by two sites).
PER 50 ms BLOCK (channel mixed to DC, decimated x16 to 15 kS/s; 750 samples):
  cf     coherent carrier fraction = abs(sum z e^(-j2pi f t))^2 / (N sum abs(z)^2) at the block's peak frequency f (Hann-FFT peak,
         parabolic): exactly 1 for a pure carrier, SNR/(1+SNR) in noise, small under modulation. (A peak-BIN fraction cannot
         reach 0.6 on a windowed tone; the selftest caught that before the freeze.)
  audio  FM-discriminator output (instantaneous frequency), power in 300-3000 Hz; A_THR = 10 dB above the record's 10th-percentile
         block audio power
  clean  cf >= CF_THR (0.60, the 09-12 table's middle row)
  quiet  audio <= A_THR
PAUSES  runs of consecutive clean blocks. short = run < 0.6 s; long = run >= 1.0 s.
REGISTERED TESTS
  P1 MECHANISM  CONFIRMED iff >= 90 % of clean blocks are quiet (the carrier is clean because the speech has paused).
                Reported with the converse: the fraction of quiet blocks that are clean.
  P2 CYCLE      the broadcast loop repeats its messages verbatim until a product is updated, so the whole clean/speech pattern
                should repeat at the loop period. Normalised autocorrelation of the 50 ms CLEAN-BLOCK sequence over lags 30 s to
                30 min (FFT). CYCLE-PREDICTABLE iff max r >= 0.30 at a lag L in [60 s, 20 min] AND r(2L) >= 0.20 when
                2L <= record/2 (else r(L) alone, and the verdict says single-period). Otherwise NOT SHOWN at this record length.
                (Revised before the freeze: an onset indicator of pauses >= 1 s was swamped by sentence pauses in the selftest.)
  P3 CADENCE    short-pause onsets as a 50 ms block indicator: max normalised autocorrelation over lags 1-60 s < 0.20, i.e. no
                within-speech cadence (replicating 09-12).
PREDICTIONS (Bob's model): P1 CONFIRMED; long pauses present (>= 1 % of the record in runs >= 1 s); P2 CYCLE-PREDICTABLE;
  P3 no cadence.
ALSO REPORTED  the carrier frequency per clean block (peak bin, parabolic), with its sd, and the run-length histogram.
usage: noaapauses.py HOST:PATH.u8 [--fs 240000] [--fc 162.475e6] [--ch 162.425e6] [--out FILE.json]   |   noaapauses.py --selftest"""
import json, subprocess, sys
import numpy as np

FS_IN, DEC, BLK_S, NFFT = 240000.0, 16, 0.05, 1024
CF_THR, A_DB, SHORT_S, LONG_S = 0.60, 10.0, 0.6, 1.0
P1_FRAC, P2_R, P2_R2, P3_R = 0.90, 0.30, 0.20, 0.20


def block_metrics(z, fs):
    """z: complex baseband at fs (channel at DC). Returns per-block cf, audio power and peak frequency."""
    n = int(round(BLK_S * fs)); nb = len(z) // n; z = z[:nb * n].reshape(nb, n)
    w = np.hanning(n); X = np.fft.fft(z * w, NFFT, axis=1); P = np.abs(X) ** 2
    k = np.argmax(P, axis=1)
    a, b, c = (np.log(P[np.arange(nb), (k + d) % NFFT] + 1e-30) for d in (-1, 0, 1))
    frac = 0.5 * (a - c) / (a - 2 * b + c + 1e-30); kk = np.where(k > NFFT // 2, k - NFFT, k)
    fpk = (kk + frac) * fs / NFFT
    tt = np.arange(n) / fs
    cf = np.abs((z * np.exp(-2j * np.pi * fpk[:, None] * tt[None, :])).sum(axis=1)) ** 2 / (n * (np.abs(z) ** 2).sum(axis=1))
    inst = np.angle(z[:, 1:] * np.conj(z[:, :-1])) * fs / (2 * np.pi)           # FM discriminator, Hz
    A = np.fft.rfft((inst - inst.mean(axis=1, keepdims=True)) * np.hanning(n - 1), axis=1)
    fa = np.fft.rfftfreq(n - 1, 1 / fs); band = (fa >= 300) & (fa <= 3000)
    aud = (np.abs(A[:, band]) ** 2).sum(axis=1)
    return cf, aud, fpk


def runs(mask):
    """(start, length) of runs of True, in blocks."""
    m = np.r_[False, mask, False].astype(int); d = np.diff(m)
    s = np.flatnonzero(d == 1); e = np.flatnonzero(d == -1); return s, e - s


def acf(x, lags):
    x = x - x.mean(); v = np.dot(x, x)
    return np.array([np.dot(x[:-L], x[L:]) / v if 0 < L < len(x) and v > 0 else 0.0 for L in lags])


def judge(cf, aud, fpk):
    nb = len(cf); rec_s = nb * BLK_S
    a_thr = np.percentile(aud, 10) * 10 ** (A_DB / 10)
    clean = cf >= CF_THR; quiet = aud <= a_thr
    p1 = float(np.mean(quiet[clean])) if clean.any() else float("nan"); conv = float(np.mean(clean[quiet])) if quiet.any() else float("nan")
    s, L = runs(clean); dur = L * BLK_S
    short = s[dur < SHORT_S]; long_ = s[dur >= LONG_S]
    sec = int(rec_s)
    def ind(starts, smooth):
        v = np.zeros(sec); t = (starts * BLK_S).astype(int); v[t[t < sec]] = 1
        return np.convolve(v, np.ones(smooth), "same") if smooth > 1 else v
    x = clean.astype(float) - clean.mean(); N = len(x); F = np.fft.rfft(x, 2 * N); ac = np.fft.irfft(np.abs(F) ** 2)[:N]
    ac = ac / ac[0] if ac[0] > 0 else ac
    bps = int(round(1 / BLK_S)); lo, hi = 30 * bps, min(1800 * bps, N // 2)
    if hi > lo:
        lags = np.arange(lo, hi); win = (lags >= 60 * bps) & (lags <= 1200 * bps)
        i = int(np.argmax(np.where(win, ac[lags], -9))); Lp = int(lags[i]); rp = float(ac[Lp])
        r2 = float(ac[2 * Lp]) if 2 * Lp <= N // 2 else None
        cyc = rp >= P2_R and (r2 is None or r2 >= P2_R2)
        p2 = {"lag_s": round(Lp * BLK_S, 2), "r": round(rp, 3), "r_2L": None if r2 is None else round(r2, 3),
              "verdict": ("CYCLE-PREDICTABLE" + (" (single-period: 2L beyond record/2)" if r2 is None else "")) if cyc else "NOT SHOWN at this record length"}
    else:
        p2 = {"verdict": "NOT SHOWN (record too short)"}
    v = np.zeros(nb); v[short] = 1; v = v - v.mean(); Fv = np.fft.rfft(v, 2 * nb); av = np.fft.irfft(np.abs(Fv) ** 2)[:nb]
    av = av / av[0] if av[0] > 0 else av; lagsC = np.arange(int(1 / BLK_S), min(int(60 / BLK_S) + 1, nb))
    rC = av[lagsC] if len(lagsC) else np.zeros(1)
    p3 = {"max_r": round(float(rC.max()), 3), "at_s": round(float(lagsC[int(np.argmax(rC))] * BLK_S), 2) if len(lagsC) else None,
          "verdict": "no cadence" if rC.max() < P3_R else "CADENCE"}
    fc = fpk[clean]
    hist = {f"{lo}-{hi}s": int(np.sum((dur >= lo) & (dur < hi))) for lo, hi in ((0.05, 0.2), (0.2, 0.6), (0.6, 1.0), (1.0, 2.0), (2.0, 5.0), (5.0, 1e9))}
    return {"record_s": round(rec_s, 1), "blocks": nb, "clean_frac": round(float(clean.mean()), 3),
            "P1": {"quiet_given_clean": round(p1, 3), "clean_given_quiet": round(conv, 3), "verdict": "CONFIRMED" if p1 >= P1_FRAC else "NOT CONFIRMED"},
            "long_pause_time_frac": round(float(dur[dur >= LONG_S].sum() / rec_s), 4), "n_short": int(len(short)), "n_long": int(len(long_)),
            "run_mean_s": round(float(dur.mean()), 3) if len(dur) else None, "run_hist": hist, "P2": p2, "P3": p3,
            "carrier_hz": {"median": round(float(np.median(fc)), 2) if len(fc) else None, "sd": round(float(np.std(fc)), 2) if len(fc) else None},
            "prediction_long_ge_1pct": bool(dur[dur >= LONG_S].sum() / rec_s >= 0.01)}


def stream(spec, fs, fc, ch, chunk_s=10.0):
    host, path = spec.split(":", 1); n = int(fs * chunk_s); off = ch - fc
    p = subprocess.Popen(["ssh", host, f"cat {path}"], stdout=subprocess.PIPE, bufsize=1 << 22)
    cfs, auds, fps = [], [], []; t0 = 0; carry = np.zeros(0, np.complex64); blk = int(round(BLK_S * fs / DEC))
    while True:
        b = p.stdout.read(2 * n)
        if not b: break
        u = np.frombuffer(b, np.uint8).astype(np.float32); x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)) / 127.5
        t = (t0 + np.arange(len(x))) / fs; t0 += len(x)
        y = x * np.exp(-2j * np.pi * off * t); m = (len(y) // DEC) * DEC
        z = np.concatenate([carry, y[:m].reshape(-1, DEC).mean(axis=1).astype(np.complex64)])
        k = (len(z) // blk) * blk; carry = z[k:]
        c, a, f = block_metrics(z[:k], fs / DEC); cfs.append(c); auds.append(a); fps.append(f)
    p.wait(); return np.concatenate(cfs), np.concatenate(auds), np.concatenate(fps)


def selftest():
    fs = FS_IN / DEC; rng = np.random.default_rng(5)
    def pattern(seconds):                                # words 0.25-0.6 s, pauses 0.15-0.4 s; a 1.2 s pause every ~8 words; a 2.5 s gap per segment
        n = int(seconds * fs); speech = np.ones(n, bool); pos = 0; nxt_s = rng.integers(5, 13); nxt_g = rng.integers(30, 60)
        while pos < n:
            pos += int(rng.uniform(0.25, 0.6) * fs); g = int(rng.uniform(0.15, 0.4) * fs); nxt_s -= 1; nxt_g -= 1
            if nxt_s <= 0: g = int(rng.uniform(0.9, 1.4) * fs); nxt_s = rng.integers(5, 13)   # sentence: 5-12 words
            if nxt_g <= 0: g = int(rng.uniform(2.0, 3.0) * fs); nxt_g = rng.integers(30, 60)  # segment
            speech[pos:pos + g] = False; pos += g
        return speech[:n]
    def synth(minutes, cycle_s):
        n = int(minutes * 60 * fs); t = np.arange(n) / fs
        if cycle_s:                                      # the loop: ONE cycle's speech pattern, repeated verbatim
            one = pattern(cycle_s); speech = np.tile(one, int(np.ceil(n / len(one))))[:n]
        else:                                            # control: a fresh pattern throughout, nothing repeats
            speech = pattern(n / fs)
        v = np.convolve(rng.normal(size=n), np.ones(5) / 5, "same"); v /= np.std(v)
        ph = 2 * np.pi * np.cumsum(np.where(speech, 2500.0 * v, 0.0)) / fs
        return (np.exp(1j * (ph + 2 * np.pi * 37.0 * t)) + 0.03 * (rng.normal(size=n) + 1j * rng.normal(size=n))).astype(np.complex64)
    out = {}
    for name, cyc in (("cycle 150 s", 150.0), ("no cycle", None)):
        z = synth(30, cyc); c, a, f = block_metrics(z, fs); out[name] = judge(c, a, f)
        r = out[name]; print(f"  {name:12s} clean {r['clean_frac']}  P1 {r['P1']}  long {r['n_long']}  P2 {r['P2']}  P3 {r['P3']}  carrier {r['carrier_hz']}")
    A, B = out["cycle 150 s"], out["no cycle"]
    assert A["P1"]["verdict"] == "CONFIRMED" and B["P1"]["verdict"] == "CONFIRMED", (A["P1"], B["P1"])
    assert A["P2"]["verdict"].startswith("CYCLE-PREDICTABLE") and abs(A["P2"]["lag_s"] - 150) <= 3, A["P2"]
    assert not B["P2"]["verdict"].startswith("CYCLE"), B["P2"]
    assert A["P3"]["verdict"] == "no cadence", A["P3"]
    assert abs(A["carrier_hz"]["median"] - 37.0) < 2, A["carrier_hz"]
    print("selftest OK -- clean = quiet (P1); a verbatim 150 s loop found at its lag and its double (P2); a non-repeating control not called a cycle; "
          "no word cadence (P3); carrier recovered from clean blocks")


if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    a = sys.argv[1:]; g = lambda k, d: float(a[a.index(k) + 1]) if k in a else d
    cf, aud, fpk = stream(a[0], g("--fs", FS_IN), g("--fc", 162.475e6), g("--ch", 162.425e6))
    res = judge(cf, aud, fpk); print(json.dumps(res, indent=1))
    if "--out" in a: json.dump(res, open(a[a.index("--out") + 1], "w"), indent=1)
