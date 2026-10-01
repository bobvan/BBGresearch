#!/usr/bin/env python3
"""Per-capture comb fold at one tune, DECOMPOSED into its two medians, beside the run's adj and SoC.

A fold score is a CONTRAST between two medians (GLOSSARY, discriminant), so either one can move it, and the
contrast alone cannot say which did. This reports all three series:
    on_db      the best 32 kHz cell's median across periods -- the comb
    floor_db   the median over all cells               -- the off-air band plus receiver noise
    contrast   on_db - floor_db, which is exactly uhfcombfold's score, so numbers compare directly
Reading rule: contrast falling with floor_db RISING is the band getting busier (propagation or traffic);
contrast falling with floor_db flat and on_db falling is the comb or the chain.
Joined per cycle with adj_ppb and soc_temp_c from nightscan's 'cycle' records, so a thermal story and a
propagation story can be separated rather than guessed.

Usage: combcell_series.py RUNDIR LABEL [max_captures] [--gate 8.0]   |   --selftest
"""
import json, os, sys
import numpy as np

GRIDS = [32000.0, 16000.0, 30000.0, 34000.0]
CELL = 250.0

def cell_medians(x, fs, fc, grid=32000.0, cell=CELL, nfft=8192):
    """The same PSD and fold as uhfcombfold.fold_scores, but returning the two medians rather than only
    their difference. Kept byte-for-byte compatible in method so contrast == that tool's score."""
    n = (x.size // nfft) * nfft
    seg = x[:n].reshape(-1, nfft) * np.hanning(nfft).astype(np.float32)
    psd = (np.abs(np.fft.fftshift(np.fft.fft(seg, axis=1), axes=1)) ** 2).mean(axis=0)
    f = fc + np.fft.fftshift(np.fft.fftfreq(nfft, 1 / fs))
    db = 10 * np.log10(psd + 1e-30)
    keep = (np.abs(f - fc) < 0.85e6) & (np.abs(f - fc) > 3e3)
    f, db = f[keep], db[keep]
    out = {}
    for g in GRIDS:
        ncell = int(round(g / cell)); c = ((f % g) // cell).astype(int) % ncell
        med = np.full(ncell, np.nan)
        for k in range(ncell):
            v = db[c == k]
            if v.size >= 8: med[k] = np.median(v)
        ok = ~np.isnan(med)
        on = float(np.nanmax(med)); floor = float(np.nanmedian(med[ok]))
        out[g] = {"on_db": on, "floor_db": floor, "contrast_db": on - floor,
                  "phase_hz": float(int(np.nanargmax(med)) * cell + cell / 2)}
    return out

def selftest():
    fs, fc = 2.048e6, 518.8094406e6; n = 1 << 20; t = np.arange(n) / fs; rng = np.random.default_rng(11)
    noise = (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64) * 0.01
    comb = np.zeros(n, np.complex64)
    for k in range(int((fc - 0.9e6) / 32000), int((fc + 0.9e6) / 32000) + 1):
        if k % 2 == 1:
            comb += (0.003 * np.exp(2j * np.pi * (k * 32000.0 - fc) * t + 1j * rng.uniform(0, 6.28))).astype(np.complex64)
    a = cell_medians(noise + comb, fs, fc)[32000.0]
    assert a["contrast_db"] > 10, a
    b = cell_medians(noise, fs, fc)[32000.0]
    assert b["contrast_db"] < 3, b
    # THE DECOMPOSITION MUST SEPARATE THE TWO CAUSES -- raising the FLOOR alone must drop the contrast
    # while on_db holds, and weakening the COMB alone must drop both. Each case built to fail the other.
    loud = (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64) * 0.1   # +20 dB floor
    c = cell_medians(loud + comb, fs, fc)[32000.0]
    assert c["contrast_db"] < a["contrast_db"] - 5 and c["floor_db"] > a["floor_db"] + 10, ("floor case", a, c)
    d = cell_medians(noise + comb * 0.1, fs, fc)[32000.0]
    assert d["contrast_db"] < a["contrast_db"] - 5 and abs(d["floor_db"] - a["floor_db"]) < 3, ("comb case", a, d)
    print(f"selftest OK: comb contrast {a['contrast_db']:.1f} dB (on {a['on_db']:.1f}, floor {a['floor_db']:.1f}); "
          f"noise {b['contrast_db']:.1f}; +20 dB floor -> contrast {c['contrast_db']:.1f} with floor {c['floor_db']:.1f} "
          f"(floor cause); comb -20 dB -> contrast {d['contrast_db']:.1f} with floor {d['floor_db']:.1f} (comb cause)")

def main():
    if "--selftest" in sys.argv: selftest(); return
    d, label = sys.argv[1], sys.argv[2]
    maxn = int(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else 45
    gate = float(sys.argv[sys.argv.index("--gate") + 1]) if "--gate" in sys.argv else 8.0
    rows = [json.loads(l) for l in open(os.path.join(d, "scan.jsonl"))]
    meta = [r for r in rows if r["kind"] == "meta"][-1]
    cyc = {r["cyc"]: r for r in rows if r.get("kind") == "cycle" and r["t"] >= meta["t"]}
    caps = [r for r in rows if r.get("kind") == "cap" and r.get("label") == label and "raw" in r
            and "rms" in r and r["t"] >= meta["t"]]
    caps = caps[:: max(1, len(caps) // maxn)][:maxn]
    recs = []
    for r in caps:
        u = np.fromfile(os.path.join(d, r["raw"]), np.uint8).astype(np.float32)
        x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)).astype(np.complex64) / 127.5
        m = cell_medians(x, r["rate_hz"], r["fc_hz"])
        c = cyc.get(r["cyc"], {})
        recs.append({"t": r["t"], "cyc": r["cyc"], "adj_ppb": c.get("adj_ppb"), "soc": c.get("soc_temp_c"),
                     **{k: m[32000.0][k] for k in ("on_db", "floor_db", "contrast_db", "phase_hz")},
                     "rivals": {g: round(m[g]["contrast_db"], 2) for g in GRIDS if g != 32000.0}})
    print(json.dumps({"dir": d, "label": label, "fc_hz": caps[0]["fc_hz"], "gain_db": caps[0]["gain_db"],
                      "n": len(recs), "gate_db": gate, "recs": recs}))
    arr = lambda k: np.array([r[k] for r in recs], float)
    con, flo, on = arr("contrast_db"), arr("floor_db"), arr("on_db")
    print(f"# {d} '{label}'  n={len(recs)}  gain {caps[0]['gain_db']} dB", file=sys.stderr)
    for name, a in (("contrast", con), ("on-grid", on), ("floor", flo)):
        print(f"#   {name:9s} median {np.median(a):7.2f}  min {a.min():7.2f}  max {a.max():7.2f}  sd {a.std():5.2f}", file=sys.stderr)
    print(f"#   above the {gate} dB gate: {int((con >= gate).sum())} of {len(con)} captures", file=sys.stderr)
    riv = {g: np.median([r["rivals"][g] for r in recs]) for g in GRIDS if g != 32000.0}
    print(f"#   rival grids (median): " + ", ".join(f"{g/1e3:.0f} kHz {v:.2f}" for g, v in riv.items()), file=sys.stderr)
    s = arr("soc"); a_ = arr("adj_ppb")
    def cc(u, v):
        ok = np.isfinite(u) & np.isfinite(v)
        return float(np.corrcoef(u[ok], v[ok])[0, 1]) if ok.sum() > 3 else float("nan")
    print(f"#   corr: contrast~SoC {cc(con, s):+.2f}  contrast~adj {cc(con, a_):+.2f}  "
          f"floor~SoC {cc(flo, s):+.2f}  on-grid~SoC {cc(on, s):+.2f}", file=sys.stderr)
    print(f"#   SoC {np.nanmin(s):.2f}-{np.nanmax(s):.2f} C, adj {np.nanmin(a_):.0f}-{np.nanmax(a_):.0f} ppb", file=sys.stderr)

if __name__ == "__main__":
    main()
