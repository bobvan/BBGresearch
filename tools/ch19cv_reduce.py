#!/usr/bin/env python3
"""ch19cv_reduce -- two receivers' comb-corrected ch19 pilot frequency, in common view (Caleb, 2026-10-28).

Input: the lead's extract (gt ~/contobs_archive/ch19cv/ch19cv-{NewHat,MadHat}.csv; columns in its README).
Reduction, per session:  f_corr = (fc_hz + pilot_bb_hz) * (1 - eps),  with eps the SESSION's own comb fit
(mean of eps_a/eps_b; eps_ppb's sign: true sample rate = fs*(1 - eps)).  The LO and the baseband share one crystal, so
one factor scales both.  fc_hz is the integer readback, NOT the realised R820T tune: any tune intercept stays in f_corr.
Both receivers here are R820T boards at the SAME fc with 28.8 MHz crystals, so a deterministic PLL/DDC truncation is
expected to be COMMON to both and cancel in their difference -- an [A] the data can only bound, not prove.
Gate: exec_mode LOCKED, zero TP1 strays within +-60 s, epoch_ok on both arms.  Pairing: the same 30 s pn511 slot on both
hosts (start times within 15 s).

  ch19cv_reduce.py DIR [--selftest]
"""
import sys, csv, numpy as np

def load(path):
    out = []
    for r in csv.DictReader(open(path)):
        if r["exec_mode"] != "LOCKED" or r["strays_pm60s"] != "0" or r["epoch_ok"] != "1": continue
        try: ea, eb = float(r["eps_a_ppb"]), float(r["eps_b_ppb"])
        except ValueError: continue
        eps = 0.5 * (ea + eb) * 1e-9
        raw = float(r["fc_hz"]) + float(r["pilot_bb_hz"])
        out.append((float(r["t_session_start"]), raw * (1 - eps) - float(r["pilot_nominal_hz"]),
                    raw - float(r["pilot_nominal_hz"]), eps * 1e9, float(r["pilot_snr_db"])))
    return np.array(sorted(out))

def pair(a, b, tol=15.0):
    j = np.searchsorted(b[:, 0], a[:, 0]); P = []
    for i, k in enumerate(j):
        for kk in (k - 1, k):
            if 0 <= kk < len(b) and abs(b[kk, 0] - a[i, 0]) <= tol: P.append((i, kk)); break
    return np.array(P)

def hourly(t, x):
    h = np.floor(t / 3600.0); u = np.unique(h)
    return np.array([np.median(x[h == q]) for q in u if (h == q).sum() >= 30]), u

def _selftest():
    rng = np.random.default_rng(1); t = np.arange(0, 86400, 30.0); fp = 500309440.559 - 136 + 0.5 * np.sin(t / 7200)
    rows = []
    for eps_ppb in (-546.0, 573.0):
        e = eps_ppb * 1e-9; fc = 500809440.0
        # true rate fs*(1-e); the LO is fc*(1-e) from the same crystal; a true baseband b reads as b/(1-e)
        bb = (fp - fc * (1 - e)) / (1 - e) + rng.normal(0, 0.5, t.size)
        corr = (fc + bb) * (1 - e) - 500309440.559
        rows.append(corr)
    d = rows[0] - rows[1]
    assert abs(np.median(d)) < 0.1 and np.std(d) < 1.0, (np.median(d), np.std(d))
    print("selftest OK -- a common pilot read through two clocks 1.1 ppm apart corrects to the same frequency (median diff %.3f Hz)" % np.median(d))

if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest(); sys.exit(0)
    d = sys.argv[1]
    A = load(d + "/ch19cv-NewHat.csv"); B = load(d + "/ch19cv-MadHat.csv")
    P = pair(A, B)
    ta = A[P[:, 0], 0]; dc = A[P[:, 0], 1] - B[P[:, 1], 1]; du = A[P[:, 0], 2] - B[P[:, 1], 2]
    f0 = 500309440.559
    print(f"gated sessions: NESDR1 {len(A)}, NANO1 {len(B)}; same-slot pairs {len(P)}")
    for nm, X in (("NESDR1 (FoB1)", A), ("NANO1 (FoB0)", B)):
        print(f"  {nm}: eps median {np.median(X[:,3]):+.1f} ppb; corrected offset from nominal median {np.median(X[:,1]):+.2f} Hz "
              f"({np.median(X[:,1])/f0*1e9:+.1f} ppb); uncorrected {np.median(X[:,2]):+.2f} Hz")
    for nm, x in (("corrected", dc), ("uncorrected", du)):
        hm, hu = hourly(ta, x)
        print(f"  NESDR1 - NANO1, {nm}: per-pair median {np.median(x):+.2f} Hz ({np.median(x)/f0*1e9:+.2f} ppb), per-pair sd {np.std(x):.2f} Hz; "
              f"{len(hm)} hourly medians: mean {np.mean(hm):+.2f} +- {np.std(hm)/np.sqrt(len(hm)):.2f} Hz (se), sd {np.std(hm):.2f} Hz ({np.std(hm)/f0*1e9:.2f} ppb), range {hm.min():+.2f}..{hm.max():+.2f} Hz")
    for nm, X in (("NESDR1", A), ("NANO1", B)):
        hm, _ = hourly(X[:, 0], X[:, 1]); hu, _ = hourly(X[:, 0], X[:, 2])
        print(f"  {nm} alone, hourly medians: corrected sd {np.std(hm):.2f} Hz, uncorrected sd {np.std(hu):.2f} Hz")
