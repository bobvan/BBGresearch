"""Two-site comparison for a Friday window (REGISTRATION-fob1-friday items 2 and 3, with its amendments).  Survey, 2026-11-20;
hashed before FoB0's noon series was opened.  usage: two_site_friday.py friday_PREFIX.json FOB0_rsp_series.csv
FoB1: the pilot-corrected carrier per series D piece (dongle frame; changes only).  FoB0: Caleb's carrier_mid_hz, used rows.
Minute-to-minute first differences over consecutive common minutes; verdict thresholds as registered."""
import sys, json, csv, numpy as np
w = json.load(open(sys.argv[1])); f1 = {}
for t, c in zip(w["t"], w["corrected_hz"]): f1[(int(t // 3600) % 24, int(t // 60) % 60)] = c
f0 = {}
for r in csv.DictReader(open(sys.argv[2])):
    if r["used"] == "True": h, m, s = r["utc"].split(":"); f0[(int(h), int(m))] = float(r["carrier_mid_hz"])
common = sorted(set(f0) & set(f1)); tm = np.array([k[0] * 60 + k[1] for k in common]); a = np.array([f1[k] for k in common]); b = np.array([f0[k] for k in common])
cons = np.diff(tm) == 1; da = np.diff(a)[cons]; db = np.diff(b)[cons]; n = len(da)
print(f"common minutes {len(common)}; consecutive pairs {n}; FoB0 mean {b.mean():+.4f} Hz on the comb's scale (n={len(b)}); FoB1 corrected mean {a.mean():+.4f} Hz (dongle frame, arbitrary zero)")
if n < 20: print("FEWER THAN 20 PAIRS: no verdict"); sys.exit(0)
r = float(np.corrcoef(da, db)[0, 1]); rng = np.random.default_rng(1); p = float((np.abs([np.corrcoef(da, rng.permutation(db))[0, 1] for _ in range(20000)]) >= abs(r)).mean())
sa = float(da.std()); sb = float(db.std())
v = "CO-WANDERS" if (r >= 0.5 and p <= 0.01) else ("DOES NOT" if (r < 0.2 and sa <= 0.06) else "NOT DECIDED")
print(f"first differences: r = {r:+.3f}, permutation p = {p:.4f}; minute-to-minute sd FoB1 {sa:.4f} Hz, FoB0 {sb:.4f} Hz -> {v}")
json.dump(dict(common=len(common), pairs=n, r=r, p=p, sd_fob1=sa, sd_fob0=sb, verdict=v, fob0_mean=float(b.mean()), fob1_mean=float(a.mean())), open(sys.argv[1].replace(".json", "_two_site.json"), "w"), indent=1)
