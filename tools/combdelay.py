#!/usr/bin/env python3
"""Comb-line group delay inside one tuned segment.  The comb (32 kHz PEROUT -> lines on a 64 kHz grid) passes the tuner
with the broadcast signal, so phase vs RF frequency across its lines = comb time position + tuner group delay, mod 15.625 us.
Within one session, the DIFFERENCE between segments cancels the comb's arbitrary position up to a sample-count term that is
the same in every session (fixed schedule) and an eps term.  Grid by a MEDIAN over rival offsets (CLAUDE.md: notch-robust)."""
import sys, json, glob, os, numpy as np
HALF = 15.625e-6; SP = 64e3
def load(p):
    v = np.fromfile(p, dtype=np.uint8).astype(np.float32); v = (v - 127.5) / 127.5
    return (v[0::2] + 1j * v[1::2]).astype(np.complex64)
def delay(p):
    m = json.load(open(p[:-2] + "json")); fs = m["rate_hz"]; fc = m["fc_hz"]; x = load(p)
    n = 1 << 21; x = x[:len(x) // n * n].reshape(-1, n); w = np.hanning(n)
    P = np.zeros(n); X0 = None
    for blk in x:
        Xb = np.fft.fft(blk * w); P += np.abs(Xb) ** 2
    P = np.fft.fftshift(P); f = np.fft.fftshift(np.fft.fftfreq(n, 1 / fs)); df = fs / n
    use = np.abs(f) < 0.8 * fs / 2
    # grid offset: median of power at off + k*SP over k, best of 640 candidate offsets (100 Hz steps)
    ks = np.arange(-int(0.8 * fs / 2 / SP), int(0.8 * fs / 2 / SP) + 1)
    best = None
    for off in np.arange(0, SP, 100.0):
        fr = off + ks * SP; idx = np.clip(np.round((fr - f[0]) / df).astype(int), 0, n - 1)
        pk = np.array([P[max(i - 220, 0):i + 221].max() for i in idx])     # +-~215 Hz search
        s = np.median(pk)
        if best is None or s > best[0]: best = (s, off)
    off = best[1]; lines = []
    for k in ks:
        fr = off + k * SP; i = int(round((fr - f[0]) / df)); lo, hi = max(i - 220, 0), min(i + 221, n)
        j = lo + int(np.argmax(P[lo:hi])); flo = f[j]
        if abs(flo) < 15e3 or not use[j]: continue
        bg = np.median(P[max(j - 2000, 0):j + 2000])
        if P[j] < 30 * bg: continue                                           # line must stand >= 15 dB over local median
        lines.append(flo)
    lines = np.array(lines)
    # complex amplitude at each line over the WHOLE segment (phase at sample 0), refined frequency by parabolic peak
    xs = x.reshape(-1); t = np.arange(len(xs)) / fs; W = np.hanning(len(xs))
    amps = []; frs = []
    for fl in lines:
        e = np.exp(-2j * np.pi * fl * t); a = np.sum(xs * W * e)
        amps.append(a); frs.append(fl)
    amps = np.array(amps); F = fc + np.array(frs)
    ph = np.angle(amps)
    taus = np.linspace(0, HALF, 15625, endpoint=False)                         # 1 ns grid
    coh = np.abs(np.exp(1j * (ph[None, :] + 2 * np.pi * F[None, :] * taus[:, None])).sum(1)) / len(ph)
    i = int(np.argmax(coh)); return {"tau_ns": taus[i] * 1e9, "coh": float(coh[i]), "nlines": int(len(ph)),
                                     "grid_off_hz": float(off), "s_idx": m.get("sample_index_since_session"),
                                     "retunes": m.get("retunes_before"), "t": m.get("t_sample0") or m.get("t_session_start")}
if __name__ == "__main__":
    out = {}
    for p in sorted(sys.argv[1:]):
        try: out[os.path.basename(p)] = delay(p)
        except Exception as e: out[os.path.basename(p)] = {"err": str(e)}
        print(os.path.basename(p), out[os.path.basename(p)], flush=True)
    json.dump(out, open("combdelay-out.json", "w"), indent=1)
