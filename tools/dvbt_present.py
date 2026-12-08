#!/usr/bin/env python3
"""dvbt_present.py FILE (cs16 or .c64) [--rate 9142857.14] | --selftest : is a DVB-T 8K multiplex in this capture? (Caleb, 2026-12-08)
File only. The guard-interval (cyclic prefix) correlation: each OFDM symbol's last 256 samples (GI 1/32) repeat 8192 samples
later. The normalised correlation at lag 8192, summed over guard-length windows on the symbol grid and taken at its best
symbol phase, is compared with CONTROL lags that no DVB-T mode repeats at (8192 +- 137, +- 311). Needs neither the pilots
nor the mode's code rate, and the comb cannot fake it once its lines are notched (a 32 kHz comb repeats every 285.7 samples and
correlates at lags near 8192 too, which is why the notch comes first).
Prints the lag-8192 value, the controls, and PRESENT when it exceeds 3x the largest control. NOT the same normalisation
as Survey's "8k-lag correlation" (hers: 0.021 to 0.026 at FiL1; this one, taken in guard windows at the best symbol phase,
reads 0.98 on her ch 23 capture), so do not compare the two numbers.
NARROW LINES ARE NOTCHED FIRST (bins over 10 dB above their local median, typically 0.1 to 0.7 % of the band, printed):
without that, the comb's periodicity correlates at the control lags and a multiplex at EQUAL power under a comb read NOT
DETECTED (this file's selftest caught it, 2026-12-08, before any field use).
--selftest (must fire both ways): a constructed 8K multiplex under a comb at equal power PRESENT 13.7x, and 10 dB under it
12.9x (reported only); the comb alone 0.9x and noise alone 1.0x NOT DETECTED. On real data: FiL1 ch 23 PRESENT 11.6x."""
import sys, os, argparse, importlib.util
import numpy as np

N, G = 8192, 256; L = N + G
LAGS = [N, N - 311, N - 137, N + 137, N + 311]

def notch_lines(x, db=10.0, block=4096):
    """NOTCH THE NARROW LINES FIRST (CLAUDE.md, RULE 1): the comb and its sideband ladder are narrow lines and correlate at
    every lag near 8192 (found by this file's selftest, 2026-12-08: a multiplex at equal power under a comb read NOT
    DETECTED). DVB-T is broadband. One FFT of the capture; bins more than `db` over the median of their 4096-bin block are
    zeroed. Returns the cleaned signal and the fraction of bins removed (the notch's width, reported, never hidden)."""
    n = len(x); X = np.fft.fft(x); P = np.abs(X) ** 2
    nb = n // block; med = np.median(P[:nb * block].reshape(nb, block), axis=1)
    ref = np.empty(n); ref[:nb * block] = np.repeat(med, block); ref[nb * block:] = med[-1]
    kill = P > ref * 10 ** (db / 10); X[kill] = 0
    return np.fft.ifft(X).astype(np.complex64), float(kill.mean())

def detect(x, notch=True):
    """Returns (value at lag 8192, {offset: control value}, present, fraction of bins notched)."""
    frac = 0.0
    if notch: x, frac = notch_lines(x)
    n = len(x) - max(LAGS) - 1
    pw = float(np.mean(np.abs(x[:n]) ** 2))
    def corr(d):
        a = x[:n] * np.conj(x[d:d + n]); c = np.concatenate([[0], np.cumsum(a)]); m = c[G:] - c[:-G]
        S = len(m) // L; acc = np.abs(m[:S * L]).reshape(S, L).sum(axis=0)
        return float(acc.max() / (S * G * pw))
    v = {d: corr(d) for d in LAGS}
    ctl = max(v[d] for d in LAGS if d != N)
    return v[N], {d - N: v[d] for d in LAGS if d != N}, v[N] > 3 * ctl, frac

def selftest():
    """Must fire both ways: a constructed 8K multiplex under a comb is PRESENT; the comb alone and noise alone are NOT."""
    sp = importlib.util.spec_from_file_location("dvbt_timing", os.path.join(os.path.dirname(os.path.abspath(__file__)), "dvbt_timing.py"))
    D = importlib.util.module_from_spec(sp); sp.loader.exec_module(D)
    rng = np.random.default_rng(21); fs = 64e6 / 7; S = 600
    kact = np.arange(-3408, 3409); q = np.array([-7, -5, -3, -1, 1, 3, 5, 7]) / np.sqrt(42)
    pil = D.CP_8K_FROM_CENTRE; pv = (4 / 3) * rng.choice([-1, 1], len(pil))
    H = 1 + 0.4 * np.exp(-2j * np.pi * kact * 33 / N)
    mux = D.synth(rng, np.arange(S) * L * -150e-9, kact, pil, pv, q, H, N, G)
    n = len(mux); t = np.arange(n) / fs
    sq = np.sign(np.sin(2 * np.pi * 32000 * (1 + 3e-6) * t + 0.3))
    comb = np.fft.ifft(np.where(np.abs(np.fft.fftfreq(n, 1 / fs)) < 4.4e6, np.fft.fft(sq), 0)) * np.exp(2j * np.pi * 41.0 * t)
    def at(sig, pwr_db): return sig / np.sqrt(np.mean(np.abs(sig) ** 2)) * 10 ** (pwr_db / 20)
    noise = (rng.standard_normal(n) + 1j * rng.standard_normal(n)) / np.sqrt(2)
    cases = [("multiplex, comb at equal power, noise -20 dB", at(mux, 0) + at(comb, 0) + at(noise, -20), True),
             ("multiplex 10 dB under the comb, noise -20 dB", at(mux, -10) + at(comb, 0) + at(noise, -20), None),
             ("comb alone, noise -20 dB", at(comb, 0) + at(noise, -20), False),
             ("noise alone", at(noise, 0), False)]
    ok = True
    for name, x, want in cases:
        v, ctl, pres, frac = detect(x.astype(np.complex64))
        mark = "" if want is None else ("ok" if pres == want else "WRONG")
        if want is not None and pres != want: ok = False
        print("  %-46s notched %.2f %% of bins; lag 8192 %.4f, largest control %.4f, ratio %5.1f -> %-12s %s" % (name, 100 * frac, v, max(ctl.values()), v / max(ctl.values()),
              "PRESENT" if pres else "NOT DETECTED", mark if want is not None else "(the limit, reported only)"))
    print("selftest", "PASS" if ok else "FAIL")
    return ok

if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file"); ap.add_argument("--rate", type=float, default=64e6 / 7)
    A = ap.parse_args()
    if A.file.endswith(".c64"):
        x = np.fromfile(A.file, dtype=np.complex64)
    else:
        raw = np.fromfile(A.file, dtype=np.int16).astype(np.float32); x = ((raw[0::2] + 1j * raw[1::2]) / 32768).astype(np.complex64); del raw
    v, ctl, pres, frac = detect(x)
    print("%s: narrow lines notched (%.2f %% of bins); lag 8192 %.4f; controls %s; ratio %.1f -> %s" % (A.file, 100 * frac, v, " ".join("%+d:%.4f" % (d, c) for d, c in ctl.items()),
          v / max(ctl.values()), "PRESENT" if pres else "NOT DETECTED"))
