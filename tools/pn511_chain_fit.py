#!/usr/bin/env python3
"""Night-long station field-clock fit from pn511_arrivals rows.

For each (dongle, channel): arrival a = t_host + idx/rate for fields with sn>8.  Within a capture the field
index fi is relative to the capture's global max; captures are chained into one absolute field count N by
predicting the next capture's phase from the running fit (240 s * 1e-7 ~ 24 us << 12 ms half-cell, so the
integer is unambiguous).  Fit a = a0 + T*N (T = field period as seen in host time); per-capture residual
(median over its fields) = host-epoch jitter + station clock wander + host clock wander.
"""
import sys, json, numpy as np
from collections import defaultdict
rows = [json.loads(l) for l in open(sys.argv[1])]
by = defaultdict(list)
for r in rows: by[(r['dongle'], r['ch'])].append(r)
FIELD_T = 313*832/(4.5e6*684/286)
res_tab = {}
for (dg, ch), rs in sorted(by.items()):
    rs.sort(key=lambda r: r['t_host'])
    caps = []
    for r in rs:
        idx = np.array(r['idx']); sn = np.array(r['sn']); fi = np.array(r['fi'], float)
        g = sn > 8
        if g.sum() < 6: continue
        a = r['t_host'] + idx[g]/r['rate']            # host-time arrival of each field, s
        caps.append((r['cyc'], fi[g], a, r['t_host']))
    if len(caps) < 2: continue
    # chain: capture 0 defines N = fi; for later captures choose the integer offset that puts the first field
    # nearest the running linear prediction
    N_all=[]; A_all=[]; cyc_all=[]
    N0 = caps[0][1]; A0 = caps[0][2]
    N_all.append(N0); A_all.append(A0); cyc_all.append(np.full(N0.size, caps[0][0]))
    co = np.polyfit(N0, A0, 1)                        # slope ~ FIELD_T
    for cyc, fi, a, th in caps[1:]:
        Npred = (a[0] - co[1])/co[0]                  # predicted absolute field count of the first field
        k = round(Npred - fi[0])
        N = fi + k
        N_all.append(N); A_all.append(a); cyc_all.append(np.full(N.size, cyc))
        Nc = np.concatenate(N_all); Ac = np.concatenate(A_all)
        co = np.polyfit(Nc, Ac, 1)
    N = np.concatenate(N_all); A = np.concatenate(A_all); C = np.concatenate(cyc_all)
    co = np.polyfit(N, A, 1); res = A - np.polyval(co, N)
    T = co[0]; ppm = (T/FIELD_T - 1)*1e6
    per = {}
    for c in np.unique(C):
        m = C == c; per[int(c)] = (float(np.median(res[m])), float(np.median(np.abs(res[m]-np.median(res[m])))*1.4826), int(m.sum()))
    rc = np.array([v[0] for v in per.values()]); wf = np.array([v[1] for v in per.values()])
    print(f"{dg:7s} ch{ch:2d}: {len(per):3d} captures, field period in host time {T*1e3:.7f} ms "
          f"({ppm:+.3f} ppm vs nominal); per-capture residual sd {np.std(rc)*1e3:.3f} ms, MAD {np.median(np.abs(rc-np.median(rc)))*1.4826*1e3:.3f} ms, "
          f"range {rc.min()*1e3:+.2f}..{rc.max()*1e3:+.2f} ms; within-capture field scatter median {np.median(wf)*1e9:.0f} ns")
    res_tab[(dg, ch)] = (per, co)
# same-host pair: BBG0 vs NESDR1 on each channel -- capture-start jitter with station and host clock cancelled
print()
for ch in sorted({ch for (_, ch) in res_tab}):
    if ('BBG0', ch) in res_tab and ('NESDR1', ch) in res_tab:
        pa, ca = res_tab[('BBG0', ch)]; pb, cb = res_tab[('NESDR1', ch)]
        # compare raw host-time phase of the two dongles: offset of their fitted lines, removing a constant
        common = sorted(set(pa) & set(pb))
        d = np.array([pa[c][0] - pb[c][0] for c in common])
        print(f"FoB1 BBG0-NESDR1 ch{ch}: {len(common)} common captures, residual difference sd {np.std(d)*1e3:.3f} ms, MAD {np.median(np.abs(d-np.median(d)))*1.4826*1e3:.3f} ms")
    if ('NANO1', ch) in res_tab and ('BBG0', ch) in res_tab:
        pa, ca = res_tab[('NANO1', ch)]; pb, cb = res_tab[('BBG0', ch)]
        common = sorted(set(pa) & set(pb))
        d = np.array([pa[c][0] - pb[c][0] for c in common])
        print(f"FoB0 NANO1 - FoB1 BBG0 ch{ch}: {len(common)} common captures, residual difference sd {np.std(d)*1e3:.3f} ms, MAD {np.median(np.abs(d-np.median(d)))*1.4826*1e3:.3f} ms; station period FoB0 {ca[0]*1e3:.7f} vs FoB1 {cb[0]*1e3:.7f} ms -> ratio-1 = {(ca[0]/cb[0]-1)*1e9:+.1f} ppb")
json.dump({f"{k[0]}:{k[1]}": {"per": v[0], "co": list(v[1])} for k, v in res_tab.items()}, open('arrivals_fit.json', 'w'))
