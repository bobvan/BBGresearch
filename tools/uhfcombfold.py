#!/usr/bin/env python3
"""Is the comb in the tuner-mode raw at VHF/UHF? Fold each raw capture's PSD on candidate grids.

Per capture: PSD at 250 Hz bins (8192-pt Hann, ~128 segments averaged), absolute frequency axis.
Fold on a grid of spacing S: cell = (f mod S) // 250 Hz; per cell take the MEDIAN across the ~60
periods in the span (a lone carrier occupies one period and cannot move a median), then score =
best cell minus the median of all cells, in dB. A real comb gives a structured spread across rival
spacings (32 k high, 16 k half, 30 k/34 k nothing); a strong carrier gives a flat one.
Usage: uhfcombfold.py RUNDIR LABEL [max_captures]   e.g. run1/BBG0 "ATSC ch22" 30;  --selftest

RECORD: 2026-09-28 this found the comb in NewHat's run1 raw at 175 MHz (23.3 dB vs 1.2-1.5 on rival grids),
89 MHz (10.4) and 519 MHz (5.6 / 8.0 on the two dongles) after two other detectors had called it absent --
"a single-detector negative is not an absence". The median-across-periods is what makes a lone pilot unable
to masquerade; the rival grids are the flat-spread tell (CLAUDE.md RULE 1).
"""
import json, sys, os
import numpy as np

GRIDS = [32000.0, 16000.0, 30000.0, 34000.0, 64000.0]
CELL = 250.0

def fold_scores(x, fs, fc, nfft=8192):
    """Return ({grid: score_dB}, n_line_bins_at_best_32k_phase) for one capture."""
    n = (x.size // nfft) * nfft
    seg = x[:n].reshape(-1, nfft) * np.hanning(nfft).astype(np.float32)
    psd = (np.abs(np.fft.fftshift(np.fft.fft(seg, axis=1), axes=1)) ** 2).mean(axis=0)
    f = fc + np.fft.fftshift(np.fft.fftfreq(nfft, 1 / fs))
    db = 10 * np.log10(psd + 1e-30)
    keep = (np.abs(f - fc) < 0.85e6) & (np.abs(f - fc) > 3e3)          # roll-off and DC out
    f, db = f[keep], db[keep]
    scores = {}; nline = 0
    for g in GRIDS:
        ncell = int(round(g / CELL)); cell = ((f % g) // CELL).astype(int) % ncell
        med = np.full(ncell, np.nan)
        for c in range(ncell):
            v = db[cell == c]
            if v.size >= 8: med[c] = np.median(v)
        ok = ~np.isnan(med)
        scores[g] = float(np.nanmax(med) - np.nanmedian(med[ok]))
        if g == 32000.0:
            best = int(np.nanargmax(med)); sel = db[cell == best]
            nline = int(np.sum(sel > np.median(db) + 8))
    return scores, nline

def selftest():
    """FIRE both branches: a synthetic odd-harmonic comb must score high on 32 k and ~0 on 30/34 k;
    a single strong carrier on noise must score FLAT across grids (the carrier masquerade)."""
    fs, fc = 2.048e6, 174.8094406e6; n = 1 << 20; t = np.arange(n) / fs; rng = np.random.default_rng(3)
    noise = (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64) * 0.01
    comb = np.zeros(n, np.complex64)
    for k in range(int((fc - 0.9e6) / 32000), int((fc + 0.9e6) / 32000) + 1):
        if k % 2 == 1: comb += (0.003 * np.exp(2j * np.pi * (k * 32000.0 - fc) * t + 1j * rng.uniform(0, 6.28))).astype(np.complex64)
    s, nl = fold_scores(noise + comb, fs, fc)
    assert s[32000.0] > 10 and s[64000.0] > 10 and s[30000.0] < 3 and s[34000.0] < 3 and nl > 20, (s, nl)
    s2, _ = fold_scores(noise + (0.2 * np.exp(2j * np.pi * 123456.0 * t)).astype(np.complex64), fs, fc)
    assert max(s2.values()) < 3, ("a lone carrier moved the fold", s2)
    s3, _ = fold_scores(noise, fs, fc); assert max(s3.values()) < 3, s3
    print(f"selftest OK: comb 32k {s[32000.0]:.1f} dB, 30k {s[30000.0]:.1f}, lone carrier max {max(s2.values()):.1f}, noise max {max(s3.values()):.1f}")

def main():
    if "--selftest" in sys.argv: selftest(); return
    d, label = sys.argv[1], sys.argv[2]; maxn = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    rows = [json.loads(l) for l in open(os.path.join(d, "scan.jsonl"))]
    caps = [r for r in rows if r.get("kind") == "cap" and r.get("label") == label and "raw" in r and "rms" in r]
    caps = caps[:: max(1, len(caps) // maxn)][:maxn]
    out = {g: [] for g in GRIDS}; nline = []
    for r in caps:
        u = np.fromfile(os.path.join(d, r["raw"]), np.uint8).astype(np.float32)
        x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)).astype(np.complex64) / 127.5
        s, nl = fold_scores(x, r["rate_hz"], r["fc_hz"])
        for g in GRIDS: out[g].append(s[g])
        nline.append(nl)
    print(f"{d} '{label}': {len(caps)} captures, fc {caps[0]['fc_hz']/1e6:.4f} MHz, gain {caps[0]['gain_db']}")
    for g in GRIDS:
        a = np.array(out[g]); print(f"   fold on {g/1e3:5.1f} kHz: score median {np.median(a):5.2f} dB  (min {a.min():5.2f}, max {a.max():5.2f})")
    print(f"   bins >8 dB over the band median at the best 32 kHz phase: median {np.median(nline):.0f} of ~53 periods")

if __name__ == "__main__":
    main()
