#!/usr/bin/env python3
"""Two-site RDS comparison (registration f96ca3b6 + AMENDMENT-1): pairs = the same clock-time group (station, named minute,
and, for stations sending two copies, the same copy) decoded by redsea at both sites; d = e(FoB1) - e(FoB0)."""
import json, glob, os, numpy as np, collections
def load(site):
    out = collections.defaultdict(list); yld = collections.defaultdict(list)
    for f in sorted(glob.glob(f"red{site}/*.jsonl")):
        tag = os.path.basename(f)[:-6]; st = tag.split("_")[1]
        try: meta = json.load(open(f"red{site}/{tag}.meta.json"))
        except Exception: continue
        line = meta["line"]; Tg = 104 * 16 / meta["pilot_hz"]; n = 0
        for l in open(f):
            try: g = json.loads(l)
            except Exception: continue
            n += 1
            if g.get("group") != "4A" or not g.get("clock_time"): continue
            raw = g.get("raw_data", "")
            if "----" in raw: continue
            t_end = line["t0"] + (g["time_from_start"] + Tg) * meta["k"] * meta["fs_mpx"] / line["rate"]
            b = [int(x, 16) for x in raw.split()]; mjd = ((b[1] & 3) << 15) | (b[2] >> 1); hour = ((b[2] & 1) << 4) | (b[3] >> 12); minute = (b[3] >> 6) & 63
            named = (mjd - 40587) * 86400 + hour * 3600 + minute * 60
            out[st].append(dict(slot=tag.split("_")[0], t_end=t_end, named=named, e=t_end - named, off=b[3] & 0x3F))
        yld[st].append((n, meta.get("clip"), abs(line["rate_ppm"]) <= 10 and line["latency_median_minus_min_s"] <= 0.05))
    return out, yld
A, ya = load(0); B, yb = load(1); allD = []
print("station | groups per 130 s (median) FoB0 / FoB1 | clock-time groups FoB0 / FoB1 | pairs | d = e(FoB1) - e(FoB0), ms: median, min..max | verdict")
for st in ("90.1", "91.5", "94.3", "101.1", "101.9", "104.3", "104.7"):
    a, b = A.get(st, []), B.get(st, []); pairs = []
    for x in a:
        m = [y for y in b if y["named"] == x["named"] and abs(y["t_end"] - x["t_end"]) < 2.0]      # same minute named AND the same copy (arrivals within 2 s)
        if m: pairs.append((1e3 * (m[0]["e"] - x["e"]), x, m[0]))
    d = np.array([p[0] for p in pairs]); allD += list(d)
    ga = int(np.median([n for n, _, _ in ya.get(st, [(0, 0, 0)])])); gb = int(np.median([n for n, _, _ in yb.get(st, [(0, 0, 0)])]))
    ver = "not compared" if len(d) == 0 else ("SAME AT BOTH SITES" if np.all(np.abs(d) <= 100) else "DIFFERENT")
    gates = (sum(1 for _, _, g in ya.get(st, []) if not g), sum(1 for _, _, g in yb.get(st, []) if not g)); clips = max([c or 0 for _, c, _ in yb.get(st, [(0, 0, 0)])])
    print(f"{st:>6} | {ga:5d} / {gb:5d} | {len(a):3d} / {len(b):3d} | {len(d):3d} | " + (f"{np.median(d):+7.2f}, {d.min():+7.2f} .. {d.max():+7.2f}" if len(d) else "      —      ") + f" | {ver}   (timing-gate failures FoB0/FoB1 {gates}, worst FoB1 clip {clips:.1e})")
    if len(d): print(f"         fields equal in all pairs: {all(p[1]['off'] == p[2]['off'] for p in pairs)};  e at FoB0 over the window: {min(p[1]['e'] for p in pairs):.3f} .. {max(p[1]['e'] for p in pairs):.3f} s")
allD = np.array(allD); print(f"all pairs: n {allD.size}, median d {np.median(allD):+.2f} ms, robust sd {1.4826*np.median(np.abs(allD-np.median(allD))):.2f} ms, range {allD.min():+.2f} .. {allD.max():+.2f} ms")
