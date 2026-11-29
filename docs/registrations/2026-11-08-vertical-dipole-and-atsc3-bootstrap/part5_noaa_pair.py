#!/usr/bin/env python3
"""Part 5 (AMENDMENT-4, 604897ac): KZZ81 (162.425) vs KWO39 (162.550) from the P2 vertical 90-min record (one capture).
Per channel: the FROZEN noaapauses block metrics (sha 490331ca) give, per 50 ms block, the clean flag (cf >= 0.60) and the
carrier frequency (peak, parabolic). Per 10-min window, the median carrier frequency over that channel's clean blocks.
D = f_KWO39 - f_KZZ81 per window (the 125 kHz nominal spacing is removed by mixing each channel to DC), in ppb of 162.5 MHz.
(N1) |D| <= 2 ppb in every window with >= 20 clean blocks per station -> CONSISTENT with a shared (GNSS) reference.
(N2) otherwise -> at least one station on its own reference. Receiver additive offset cancels; its scale error leaks
125 kHz x ~1 ppm ~ 0.8 ppb (bound, stated). usage: part5_noaa_pair.py FILE.u8 OUT.json"""
import sys, json, hashlib, importlib.util
import numpy as np
TOOL = "/home/bob/git/BBGresearch-survey/tools/noaapauses.py"
h = hashlib.sha256(open(TOOL, "rb").read()).hexdigest(); assert h.startswith("490331ca"), h
spec = importlib.util.spec_from_file_location("noaapauses", TOOL); N = importlib.util.module_from_spec(spec); spec.loader.exec_module(N)
W = __import__("importlib").import_module
sys.path.insert(0, "/home/bob/git/BBGresearch-survey/NOTES/vdipole-20261108")
from part2_noaa_local import stream_local  # noqa: E402  (same I/O wrapper; it runs its own __main__ only when executed)

FS, BLK = 240000.0, 0.05
out = {}
per = {}
for name, ch in (("KZZ81", 162.425e6), ("KWO39", 162.550e6)):
    cf, aud, fpk = stream_local(sys.argv[1], ch=ch)
    clean = cf >= N.CF_THR
    per[name] = (clean, fpk)
nwin = int(600 / BLK)
rows = []
nb = min(len(per["KZZ81"][0]), len(per["KWO39"][0]))
for w0 in range(0, nb - nwin + 1, nwin):
    r = {"window_start_s": w0 * BLK}
    fz = {}
    for name in ("KZZ81", "KWO39"):
        c, f = per[name][0][w0:w0 + nwin], per[name][1][w0:w0 + nwin]
        r[name + "_n_clean"] = int(c.sum()); fz[name] = float(np.median(f[c])) if c.sum() else None
        r[name + "_hz"] = fz[name]
    if r["KZZ81_n_clean"] >= 20 and r["KWO39_n_clean"] >= 20:
        d = fz["KWO39"] - fz["KZZ81"]; r["D_hz"] = d; r["D_ppb"] = d / 162.5e6 * 1e9
    rows.append(r)
scored = [r for r in rows if "D_ppb" in r]
out = dict(frozen_tool_sha256=h, windows=rows, n_scored=len(scored),
           verdict=("N1 CONSISTENT with a shared reference" if scored and all(abs(r["D_ppb"]) <= 2 for r in scored) else
                    ("N2 separate references" if scored else "NO WINDOW SCORABLE")),
           leak_bound_ppb=0.8)
json.dump(out, open(sys.argv[2], "w"), indent=1); print(json.dumps(out, indent=1))
