#!/usr/bin/env python3
"""Score the one-day RDS track (REGISTRATION f2ac0b72, AMENDMENT-1 sawtooth, AMENDMENT-2 second copies)."""
import json, glob, re, numpy as np, time
G = 104 / 1187.5
rows = {}; gate_fail = 0; nwin = 0
for f in sorted(glob.glob("out/*.out.json")):
    d = json.load(open(f)); L = d["line"]; nwin += 1
    side = json.load(open(f.replace(".out.json", ".side.json"))) if glob.glob(f.replace(".out.json", ".side.json")) else {}
    if abs(L["rate_ppm"]) > 10 or L["latency_median_minus_min_s"] > 0.05 or side.get("adc_clip_fraction", 0) > 1e-3: gate_fail += 1; continue
    for k, s in d["stations"].items():
        for c in s.get("ct", []):
            if "error_s" in c: rows.setdefault(k, []).append((c["t_group_end_unix"], c["error_s"], c["local_offset_h"], s.get("pilot_hz")))
print(f"windows {nwin}, failing the timing/clip gate {gate_fail}")
allfirst = {}
for k in sorted(rows, key=float):
    r = sorted(rows[k]); t = np.array([a for a, _, _, _ in r]); e = np.array([b for _, b, _, _ in r])
    base = np.median(e[e < np.percentile(e, 60)]) if e.size > 4 else np.median(e)
    second = (e - base > 9) & (e - base < 12); other = (np.abs(e - base) > 5) & ~second; first = ~second & ~other
    t1, e1 = t[first], e[first]; h = (t1 - t1[0]) / 3600.0
    co, cov = np.polyfit(t1 - t1[0], e1, 1, cov=True); res = e1 - np.polyval(co, t1 - t1[0]); rate_ppm = co[0] * 1e6; u_ppm = np.sqrt(cov[0, 0]) * 1e6
    # steps: change between consecutive first-copy readings > 0.15 s that persists in the next reading
    steps = [(time.strftime("%m-%d %H:%MZ", time.gmtime(t1[i + 1])), round(float(e1[i + 1] - e1[i]), 3)) for i in range(len(e1) - 2) if abs(e1[i + 1] - e1[i]) > 0.15 and abs(e1[i + 2] - e1[i]) > 0.15]
    cls = ("STEPS" if steps else "") + ((" and " if steps else "") + "DRIFTS" if abs(rate_ppm) >= 3 * u_ppm else "") or "CONSTANT"
    allfirst[k] = (t1, e1)
    print(f"{k:>6}: readings {e.size} (first {first.sum()}, second copies {second.sum()}, other {other.sum()}); span {h[-1]:.1f} h; e first {e1[0]:+.3f} last {e1[-1]:+.3f} s; "
          f"rate {rate_ppm:+.3f} +- {u_ppm:.3f} ppm; scatter about line {res.std()*1e3:.0f} ms (sawtooth alone 25 ms); steps {steps[:6]}{' ...' if len(steps) > 6 else ''}; {cls}")
    if second.sum(): print(f"         second copies: median gap {np.median(e[second]) - base:+.2f} s after the first")
    if other.sum(): print(f"         other readings (neither copy): {[round(float(x),2) for x in e[other][:8]]}")
# common mode: each station's residual about its own line, on a 20-minute grid; mean over stations
t0 = min(v[0][0] for v in allfirst.values()); grid = {}
for k, (t1, e1) in allfirst.items():
    co = np.polyfit(t1 - t0, e1, 1); res = e1 - np.polyval(co, t1 - t0)
    for a, b in zip(t1, res): grid.setdefault(int((a - t0) // 1200), {}).setdefault(k, []).append(b)
cm = [(g, np.mean([np.mean(v) for v in d.values()]), len(d)) for g, d in sorted(grid.items()) if len(d) >= 5]
arr = np.array([c[1] for c in cm]); print(f"common mode (mean residual over >=5 stations per 20 min): sd {arr.std()*1e3:.0f} ms, largest {np.abs(arr).max()*1e3:.0f} ms over {len(cm)} intervals")
