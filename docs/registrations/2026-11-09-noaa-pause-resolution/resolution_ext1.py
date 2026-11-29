# Implements REGISTRATION-ext1 (see REGISTERED_AT). runs_res() imported unchanged from resolution.py's text.
import numpy as np, json, sys, re
from scipy.signal import resample_poly
src = open("/home/bob/git/BBGresearch-survey/NOTES/noaa-resolution-20261109/resolution.py").read()
ns = {}; exec(src[src.index("def runs_res"):src.index("    return np.array(d), np.array(lens), int(clean.sum()), nb")] +
             "    return np.array(d), np.array(lens), int(clean.sum()), nb\n", {"np": np, "FS2": 15000.0}, ns)
runs_res = ns["runs_res"]
FS, FC, FS2 = 240000.0, 162.475e6, 15000.0
path = sys.argv[1]; out = {}
for ch in (162.425e6, 162.550e6):
    D, L, NC, NB = [], [], 0, 0; t0 = 0; n = int(60 * FS)
    with open(path, "rb") as fh:
        while True:
            b = fh.read(2 * n)
            if len(b) < 2 * int(FS): break
            u = np.frombuffer(b, np.uint8).astype(np.float32); x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)) / 127.5
            t = (t0 + np.arange(x.size)) / FS; t0 += x.size
            z = resample_poly(x * np.exp(-2j * np.pi * (ch - FC) * t), 1, 16)
            d, lens, nc, nb = runs_res(z); D += list(d); L += list(lens); NC += nc; NB += nb
    D, L = np.array(D), np.array(L)
    sig = lambda dd: float(np.std(dd) / 2 / (2 * np.pi * ch) * 1e12) if len(dd) > 2 else None
    bins = {"2-3 blocks": (L >= 0.1) & (L < 0.2), "4-9 blocks": (L >= 0.2) & (L < 0.5), ">=10 blocks": L >= 0.5}
    s = sig(D)
    out[f"{ch/1e6:.3f}"] = dict(n_runs=int(len(D)), clean_block_frac=round(NC / NB, 3), median_run_s=float(np.median(L)),
                                sigma_t_ps=round(s, 1), dynamic_range_decades=round(float(np.log10(6157 / s)), 2),
                                by_run_length={k: dict(n=int(m.sum()), sigma_t_ps=(round(sig(D[m]), 1) if sig(D[m]) else None)) for k, m in bins.items()})
json.dump(out, open("RESULT-ext1.json", "w"), indent=1); print(json.dumps(out, indent=1))
