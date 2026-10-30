"""pn511_pilot_offsets -- read-only, run ON a bbgld host: per pn511 channel, the comb-corrected pilot offset from nominal
in a window [T1, T2] (Unix s), gated LOCKED, zero TP1 strays within +-60 s, epoch_ok. f = (fc + bb)*(1 - eps), eps the
session mean of eps_a/eps_b (bbgld sign). Prints to stdout; writes nothing.  Caleb, 2026-10-29.
  ssh HOST "nice python3 - T1 T2" < tools/pn511_pilot_offsets.py
"""
import bisect, csv, glob, sys, socket, numpy as np
T1, T2 = float(sys.argv[1]), float(sys.argv[2])
D = "/var/lib/bbgld"
def rows(fn):
    with open(fn) as f: yield from csv.DictReader(f)
obs = {(r["t_session_start"], r["channel"]): r for r in rows(f"{D}/pn511-obs-v3.csv") if T1 <= float(r["t_session_start"]) <= T2}
ext_t, ext_m, ext_s = [], [], []
for fn in sorted(glob.glob(f"{D}/extint-*.csv")):
    with open(fn) as f:
        for line in f:
            p = line.split(",")
            try: t = float(p[0]); ph = float(p[1])
            except (ValueError, IndexError): continue
            if t < T1 - 120 or t > T2 + 120: continue
            ext_t.append(t); ext_m.append(p[7] if len(p) > 7 else ""); ext_s.append(abs(ph) > 5e6)
o = sorted(range(len(ext_t)), key=ext_t.__getitem__); ext_t = [ext_t[i] for i in o]; ext_m = [ext_m[i] for i in o]; ext_s = [ext_s[i] for i in o]
cs = [0]
for s in ext_s: cs.append(cs[-1] + s)
res = {}; nall = {}
for r in rows(f"{D}/pn511-pilot-v2.csv"):
    t = float(r["t_session_start"])
    if not (T1 <= t <= T2): continue
    ch = r["channel"]; nall[ch] = nall.get(ch, 0) + 1
    i = bisect.bisect_right(ext_t, t) - 1; lo = bisect.bisect_left(ext_t, t - 60); hi = bisect.bisect_right(ext_t, t + 60)
    if i < 0 or ext_m[i] != "LOCKED" or cs[hi] - cs[lo] or r.get("epoch_ok") != "1": continue
    b = obs.get((r["t_session_start"], ch))
    try: eps = 0.5 * (float(r["eps_a_ppb"]) + float(b["eps_b_ppb"])) * 1e-9; bb = float(r["pilot_bb_hz"]); fc = float(r["fc_hz"])
    except (TypeError, ValueError, KeyError): continue
    res.setdefault(ch, []).append(((fc + bb) * (1 - eps) - float(r["pilot_nominal_hz"]), eps * 1e9, float(r["pilot_snr_db"]), fc))
for ch in sorted(res, key=int):
    a = np.array(res[ch]); q = np.percentile(a[:, 0], [25, 75])
    print(f"{socket.gethostname()} ch{ch} fc {a[0,3]:.0f} n {len(a)}/{nall[ch]} corrected offset median {np.median(a[:,0]):+.2f} Hz IQR {q[0]:+.1f}..{q[1]:+.1f} se~{1.2533*a[:,0].std()/np.sqrt(len(a)):.2f} eps median {np.median(a[:,1]):+.1f} ppb snr {np.median(a[:,2]):.1f}")
