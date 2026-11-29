#!/usr/bin/env python3
"""Friday scorer for FoB1 (Survey, 2026-11-20; written and hashed before any Friday D or P sample was read).
Implements REGISTRATION-fob1-friday + AMENDMENT-friday-1 + AMENDMENT-friday-2, for one window:
  * each P piece: the pilot's apparent offset, read from 3.0 to 6.0 s after the first sample (64x padded spectrum, Hann);
  * REPEATABILITY: first differences of the series P readings on the one-minute cycle (the first 15 minutes), 1.4826 x MAD,
    in ppb of the crystal; the scale is USABLE iff that is <= 1.0 ppb;
  * each D piece of the series: the 10 MHz carrier in the dongle's frame (present iff over the bins-aware threshold of
    AMENDMENT-fob1-1), refined on a 64x padded spectrum; its chirp (first half minus second half);
  * corrected carrier = D offset - (pilot(t_D) - pilot at the window's first series P) x 10 MHz / F_PILOT, the pilot
    interpolated linearly in time between series P readings (held flat outside them).
Identity on the six 35 s D pieces is scored separately with fob1_score.py --noon (hash 34b3e020..., unchanged).
usage: friday_score.py DIR PREFIX F_PILOT_HZ     e.g.  friday_score.py /exp/survey/fob1_wwv_fri amch10 192309441
       friday_score.py --selftest"""
import sys, json, glob, os, numpy as np
F10 = 10e6
def read(jf):
    s = json.load(open(jf)); u = np.fromfile(os.path.join(os.path.dirname(os.path.abspath(jf)), s["file"]), np.uint8).astype(np.float32)
    return s, ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)) / 127.5, float(s["conditions"]["rate_hz"]), float(s["conditions"]["freq_hz"]), s["t_call"] + 0.25
def narrow(x, fs, fb, DEC):
    t = np.arange(len(x)) / fs; y = x * np.exp(-2j * np.pi * fb * t); m = len(y) // DEC * DEC; return y[:m].reshape(-1, DEC).mean(1), fs / DEC
def fine(z, rate, half, pad=64):
    n = len(z); Z = np.abs(np.fft.fftshift(np.fft.fft(z * np.hanning(n), pad * n))); f = np.fft.fftshift(np.fft.fftfreq(pad * n, 1 / rate)); m = np.abs(f) <= half; i = np.argmax(Z[m])
    return float(f[m][i]), float(20 * np.log10(Z[m][i] / np.median(Z[np.abs(f) <= 50.0])))
def avg_peak(z, rate, half):
    B = int(rate); k = len(z) // B; w = np.hanning(B); P = (np.abs(np.fft.fftshift(np.fft.fft(z[:k * B].reshape(k, B) * w, axis=1), axes=1)) ** 2).mean(0); f = np.fft.fftshift(np.fft.fftfreq(B, 1 / rate))
    m = np.abs(f) <= half; i = np.argmax(P[m]); return float(f[m][i]), float(10 * np.log10(P[m][i] / np.median(P[m])))
def pilot_reading(x, fs, fc, fp):
    """-> (offset Hz of the pilot from fp over 3.0-6.0 s, dB over the +-5 kHz median on the whole piece, offset over 0-3 s)."""
    z, rate = narrow(x, fs, fp - fc, 10); f0, over = avg_peak(z, rate, 5000.0)
    z2, r2 = narrow(x, fs, fp + f0 - fc, 50); a, b = int(3.0 * r2), int(6.0 * r2)
    late = fine(z2[a:b], r2, 3.0)[0] if len(z2) >= b else float("nan"); early = fine(z2[:a], r2, 3.0)[0]
    return f0 + late, over, f0 + early
def thr_db(half_hz, T): N = max(2.0, 2.0 * half_hz * T); return 10 * np.log10((np.log(N) + 0.577) / np.log(2)) + 6.0
def d_reading(x, fs, fc):
    """-> (offset Hz of the strongest line within +-100 Hz of 10 MHz, dB over the +-50 Hz median, needed dB, first-half minus second-half Hz)."""
    z, rate = narrow(x, fs, F10 - fc, 50); n = len(z); Z = np.abs(np.fft.fftshift(np.fft.fft(z * np.hanning(n), 4 * n))); f = np.fft.fftshift(np.fft.fftfreq(4 * n, 1 / rate))
    m = np.abs(f) <= 100.0; i = np.argmax(Z[m]); c = float(f[m][i]); over = float(20 * np.log10(Z[m][i] / np.median(Z[np.abs(f) <= 50.0]))); need = thr_db(100.0, len(x) / fs)
    z2, r2 = narrow(x, fs, F10 + c - fc, 50); off = fine(z2, r2, 0.3)[0]; h = len(z2) // 2
    return c + off, over, need, fine(z2[:h], r2, 0.5)[0] - fine(z2[h:], r2, 0.5)[0]
def window(P, D, fp):
    """P: list of (t, pilot offset Hz), series only, time-ordered.  D: list of (t_mid, carrier offset Hz).  -> dict."""
    tp = np.array([p[0] for p in P]); vp = np.array([p[1] for p in P])
    per = [(a, b) for a, b in zip(P, P[1:]) if abs((b[0] - a[0]) - 60.0) < 5.0 and a[0] - tp[0] < 15 * 60]          # consecutive minutes in the first 15
    d = np.array([b[1] - a[1] for a, b in per]) / fp * 1e9
    rep = float(1.4826 * np.median(np.abs(d - np.median(d)))) if len(d) >= 5 else float("nan")
    usable = bool(len(d) >= 5 and rep <= 1.0)
    td = np.array([q[0] for q in D]); vd = np.array([q[1] for q in D]); corr = vd - (np.interp(td, tp, vp) - vp[0]) * (F10 / fp) if len(P) else vd * np.nan
    return dict(n_pilot=len(P), n_periodic_pairs=len(d), repeatability_ppb=rep, usable=usable, pilot_drift_ppb=float((vp[-1] - vp[0]) / fp * 1e9) if len(P) else None,
                t=td.tolist(), raw_hz=vd.tolist(), corrected_hz=corr.tolist(), pilot_t=tp.tolist(), pilot_hz=vp.tolist())
def run(d, prefix, fp):
    P = []; D = []; rows = []
    for jf in sorted(glob.glob(f"{d}/{prefix}serpil_*.json")):
        s, x, fs, fc, t0 = read(jf); late, over, early = pilot_reading(x, fs, fc, fp); ok = over >= 20.0 and s["rail_frac"] <= 0.01 and s["report"].get("clean")
        rows.append(("P", os.path.basename(jf), t0, late, over, early, ok));  P += [(t0 + 4.5, late)] if ok else []
    for jf in sorted(glob.glob(f"{d}/{prefix}ser_*.json")):
        s, x, fs, fc, t0 = read(jf); off, over, need, chirp = d_reading(x, fs, fc); ok = over >= need and s["report"].get("clean")
        rows.append(("D", os.path.basename(jf), t0, off, over, chirp, ok)); D += [(t0 + 0.5 * len(x) / fs, off)] if ok else []
    w = window(P, D, fp); w["rows"] = [dict(kind=r[0], piece=r[1], t0=r[2], hz=r[3], over_db=r[4], other=r[5], used=bool(r[6])) for r in rows]
    np_all = sum(r[0] == "P" for r in rows); nd_all = sum(r[0] == "D" for r in rows)
    print(f"{prefix}: series P pieces {np_all} (used {len(P)}), D pieces {nd_all} (carrier present in {len(D)})")
    print(f"   pilot over the floor: median {np.median([r[4] for r in rows if r[0] == 'P']):.1f} dB; early-minus-late within a P piece: median {np.median([(r[5] - r[3]) / fp * 1e9 for r in rows if r[0] == 'P']):+.1f} ppb (the transient)")
    print(f"   REPEATABILITY: {w['repeatability_ppb']:.2f} ppb over {w['n_periodic_pairs']} consecutive-minute pairs -> scale {'USABLE' if w['usable'] else 'UNUSABLE'} (limit 1.0); pilot drift over the window {w['pilot_drift_ppb']:+.1f} ppb")
    raw = np.array(w["raw_hz"]); cor = np.array(w["corrected_hz"]); ch = np.array([r[5] for r in rows if r[0] == "D" and r[6]])
    def fd(v, t): t = np.array(t); k = np.abs(np.diff(t) - 60) < 5; return np.diff(v)[k]
    print(f"   D carrier: raw {raw.mean():+.3f} Hz (dongle frame), minute-to-minute sd raw {fd(raw, w['t']).std():.4f} Hz, corrected {fd(cor, w['t']).std():.4f} Hz; chirp inside a D piece: median {np.median(ch):+.3f} Hz")
    json.dump(w, open(f"friday_{prefix}.json", "w"), indent=1); return w
def selftest():
    rng = np.random.default_rng(4); fs = 250000.0; fp = 192309441.0; mins = 20; P = []; D = []; truth = []
    def piece(fc, f_true, eps_fn, T, amp, noise):
        n = int(T * fs); t = np.arange(n) / fs; eps = eps_fn(t); ph = 2 * np.pi * np.cumsum((f_true * (1 + eps) - fc)) / fs
        return amp * np.exp(1j * ph) + noise * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    for k in range(mins):
        amb = 2e-9 * k                                     # ambient crystal drift, 2 ppb a minute
        wander = 0.05 * np.sin(2 * np.pi * k / 7.0); truth.append(wander)
        xd = piece(9.99e6, 10e6 + wander, lambda t: -1.5e-6 + amb + 6e-9 * np.exp(-t / 20.0), 13.0, 0.02, 0.03)        # D: slow transient
        xp = piece(fp - 50000, fp, lambda t: -1.5e-6 + amb + 2e-9 * 23 / 60 + 30e-9 * np.exp(-t / 6.0), 6.0, 0.05, 0.03)   # P: 23 s later, fast transient
        tD = 1000.0 + 60 * k + 7; tP = tD + 23
        late, over, early = pilot_reading(xp, fs, fp - 50000, fp); off, ov, need, chirp = d_reading(xd, fs, 9.99e6)
        assert over >= 20 and ov >= need, (over, ov, need); P.append((tP + 4.5, late)); D.append((tD + 6.5, off))
    w = window(P, D, fp); cor = np.array(w["corrected_hz"]); raw = np.array(w["raw_hz"]); tr = np.array(truth)
    e_c = (cor - cor.mean()) - (tr - tr.mean()); e_r = (raw - raw.mean()) - (tr - tr.mean())
    assert w["usable"] and w["repeatability_ppb"] < 0.5, w["repeatability_ppb"]; assert e_c.std() < 0.01 and e_r.std() > 0.05, (e_c.std(), e_r.std())
    # a transient that does NOT repeat (random +-10 ppb per open) must be declared unusable
    P2 = [(p[0], p[1] + rng.normal(0, 10e-9) * fp) for p in P]; w2 = window(P2, D, fp); assert not w2["usable"], w2["repeatability_ppb"]
    print(f"selftest: 20 minutes, crystal drifting 2 ppb/min with a warm-up transient in every piece, carrier wandering +-0.05 Hz: repeatability {w['repeatability_ppb']:.2f} ppb, USABLE; "
          f"error of the carrier's wander raw {e_r.std():.3f} Hz, corrected {e_c.std():.4f} Hz.  A non-repeating transient (10 ppb): {w2['repeatability_ppb']:.1f} ppb, UNUSABLE.")
if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit(0)
    if sys.argv[1] == "--selftest": selftest()
    else: run(sys.argv[1], sys.argv[2], float(sys.argv[3]))
