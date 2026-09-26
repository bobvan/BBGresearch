#!/usr/bin/env python3
"""Final tables for the ch22-pilot-vs-comb run: per-estimator statistics with the estimator NAMED
beside every number, f_m from the FOLD and from the SERVO JOURNAL side by side, the lines-derived
Δf_LO in both forms (as measured, which includes (r-1)*f_pilot by construction; and pure), drift
regressions across all blocks (never endpoints), quarters, and the servo->naive-estimator prediction.
usage: ch22_final.py anchor_v3.jsonl ts2phc_freq.txt [--skip-first-hour]"""
import sys, json, numpy as np
NOM=518309440.559; CTRL=(-588.23,4.0); COMB=32000.0; M_ORDER=8
jl, ts = sys.argv[1], sys.argv[2]; skip = "--skip-first-hour" in sys.argv
rows=[json.loads(l) for l in open(jl)]
rows=[r for r in rows if "pilot_app_off_hz" in r and (r.get("sawtooth") or {}).get("m") is not None]
rows.sort(key=lambda r:r["file"])
if skip: rows=[r for r in rows if r["t_block"]-rows[0]["t_block"]>=3600]
log=np.array([[float(a),float(b)] for a,b in (l.split() for l in open(ts) if l.strip())])
T=np.array([r["t_block"] for r in rows]); adj=-np.interp(T,log[:,0],log[:,1])*1e-9   # APPLIED = -printed (ts2phc prints -adj)
cover=(T>=log[0,0])&(T<=log[-1,0])
fm_j=32000*np.mod(1953.125/(1.0+adj),1.0)                                                # N_eff = P/(tick*(1+adj)): DIVIDE
fm_f=np.array([r["sawtooth"]["f_m_hz"] for r in rows]); nk=np.array([r["sawtooth"]["f_m_n"] for r in rows])
app=np.array([r["pilot_app_off_hz"] for r in rows]); app_hz=np.array([r["pilot_app_hz"] for r in rows])
gi=np.array([r["pilot_off_hz"] for r in rows]); rr=np.array([r["r"] for r in rows]); dl=np.array([r["df_LO_median_hz"] for r in rows])
def recon(fm):
    d=np.array([min([(x%COMB)-M_ORDER*f,(x%COMB)-COMB-M_ORDER*f,(x%COMB)+COMB-M_ORDER*f],key=abs) for x,f in zip(dl,fm)])
    return app_hz-d-NOM, d
pf,d_f=recon(fm_f); pj,d_j=recon(fm_j)
dl_pure_j=d_j-(rr-1)*NOM
def sl(y,x): return float(np.polyfit(x-x.mean(),y-y.mean(),1)[0])
n=len(rows); span_h=(T[-1]-T[0])/3600
print(f"{n} blocks, {span_h:.2f} h span{' (first hour skipped)' if skip else ''}; servo journal covers {cover.mean()*100:.0f}% of block times")
print(f"applied adj: {adj.min()*1e9:+.0f}..{adj.max()*1e9:+.0f} ppb (p-p {np.ptp(adj)*1e9:.0f});  f_m(journal) {fm_j.min():.1f}..{fm_j.max():.1f} Hz;  f_m(fold) median {np.median(fm_f):.1f} sd {fm_f.std(ddof=1):.1f}, orders used {np.bincount(nk).nonzero()[0].tolist()}")
print(f"fold minus journal f_m: median {np.median(fm_f-fm_j):+.2f} Hz, sd {(fm_f-fm_j).std(ddof=1):.2f}  <- model check (16 ns tick, no free parameters)")
print("\nestimator [f_m source]              median (Hz)   sd     SEM    vs control    drift slope vs apparent (F: 0)")
for lbl,y in (("apparent, raw",app),("naive grid-indexed",gi),("sawtooth-corrected [FOLD]",pf),("sawtooth-corrected [JOURNAL]",pj)):
    s=sl(y,app) if lbl!="apparent, raw" else 1.0
    print(f"  {lbl:32s} {np.median(y):+10.2f}  {y.std(ddof=1):6.2f}  {y.std(ddof=1)/np.sqrt(n):5.2f}   {np.median(y)-CTRL[0]:+8.2f}       {s:+.2f}")
print(f"\ncontrol: X310 GPS-referenced {CTRL[0]:+.2f} +- {CTRL[1]} Hz (two hosts, one reference correction)")
print(f"lines-derived df_LO [JOURNAL], as measured (includes (r-1)*f_pilot): median {np.median(d_j):+.1f} Hz, first {d_j[0]:+.1f}, last {d_j[-1]:+.1f}")
print(f"pure R820T LO offset = that minus (r-1)*f_pilot ({np.median((rr-1)*NOM):+.1f} Hz): median {np.median(dl_pure_j):+.1f} Hz, first {dl_pure_j[0]:+.1f}, last {dl_pure_j[-1]:+.1f}")
print(f"r-1: median {np.median(rr-1)*1e6:+.4f} ppm, sd {(rr-1).std(ddof=1)*1e6:.4f}")
print("\nservo -> naive-estimator prediction (F): grid-indexed = pilot_true - m*f_m(adj)")
pred=-M_ORDER*(fm_j-fm_j[0]); obs=gi-gi[0]
print(f"  slope obs/pred {sl(obs,pred):+.2f} (F: +1);  residual sd {np.std(obs-pred,ddof=1):.1f} Hz (raw {gi.std(ddof=1):.1f})")
print("\nquarters (JOURNAL reconstruction):")
for i,ix in enumerate(np.array_split(np.arange(n),4)):
    print(f"  Q{i+1} blk {ix[0]:3d}-{ix[-1]:3d}: {np.median(pj[ix]):+8.2f} Hz sd {pj[ix].std(ddof=1):5.2f}   apparent {np.median(app[ix]):+7.1f}   adj {np.median(adj[ix])*1e9:.0f} ppb")
ev=np.array([r["lvl_even_db"]-r["lvl_odd_db"] for r in rows]); print(f"\none line family over the other: {np.median(ev):+.2f} +- {ev.std(ddof=1):.2f} dB (labels pending mechanism -> under F they stand)")
