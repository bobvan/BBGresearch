#!/usr/bin/env python3
"""External sign check of the NTP witness (Caleb, 11-06): w = o_sys - d (bbgad_ntp.observation) against HONEST EXTINT
phase_ns over the 11-01 phcrt3 log.  d = PHC - REALTIME - 37 s = -(cmp + 37e9) ns.  Right sign: EXTINT - w ~ ms;
flipped: EXTINT - w ~ 2*EXTINT (~100 ms).  Streams the EXTINT csv; read-only."""
import sys, statistics as st
phcrt, extint = sys.argv[1], sys.argv[2]
W = []
for line in open(phcrt):
    p = line.split()
    if len(p) < 3: continue
    kv = dict(x.split("=", 1) for x in p[2:] if "=" in x)
    try: t = float(p[0]); d = -(float(p[1]) + 37e9); o = float(kv["sys"])
    except (ValueError, KeyError): continue
    W.append((t, o * 1e6 - d, -d))           # w (witness, right sign), and the flipped hypothesis
t0, t1 = W[0][0], W[-1][0]
mins = {}
cols = None
for line in open(extint):
    if line.startswith("#"):
        cols = line[2:].split("  code=")[0].strip().split(","); ip = cols.index("phase_ns"); iok = cols.index("ok"); continue
    r = line.split(",")
    try: t = float(r[0])
    except ValueError: continue
    if not (t0 - 60 <= t <= t1 + 60) or r[iok] != "1": continue
    ph = float(r[ip])
    mins.setdefault(int(t // 60), []).append(ph)
res, resf = [], []
for t, w, wf in W:
    v = mins.get(int(t // 60))
    if not v or len(v) < 20: continue
    e = st.median(v)
    if abs(e - 10e6) < 0.1e6: continue           # a stray minute
    res.append(e - w); resf.append(e + w)
q = sorted(res)
print(f"span {(t1-t0)/3600:.2f} h, minutes matched {len(res)}")
print(f"right sign:  EXTINT - w  median {st.median(res)/1e6:+.3f} ms, p5 {q[len(q)//20]/1e6:+.3f}, p95 {q[-len(q)//20]/1e6:+.3f}, max|.| {max(map(abs,res))/1e6:.3f} ms")
print(f"flipped:     EXTINT + w  median {st.median(resf)/1e6:+.3f} ms  (a sign error would make THIS the small one)")
