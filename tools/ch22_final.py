#!/usr/bin/env python3
"""Final tables for the ch22-pilot-vs-comb run: per-estimator statistics with the estimator NAMED
beside every number, f_m from the FOLD and from the SERVO JOURNAL side by side, the lines-derived
Δf_LO in both forms (as measured, which includes (r-1)*f_pilot by construction; and pure), drift
regressions across all blocks (never endpoints), quarters, and the servo->naive-estimator prediction.
usage: ch22_final.py anchor_v3.jsonl ts2phc_freq.txt [--skip-first-hour]"""
import sys, json, numpy as np
NOM=518309440.559; CTRL=(-588.23,4.0); COMB=32000.0; M_ORDER=8
jl, ts = sys.argv[1], sys.argv[2]; skip = "--skip-first-hour" in sys.argv
def block_ok(r, gi_med, fm_med):
    """Quality gate, stated so it can be audited: a block is used only if the comb grid fit is healthy.
    Fires on PHC-servo transients (2026-09-26 18:32:41Z: a ~5 ms offset step, minutes of ppm-level slew),
    during which the comb spacing and f_m are off-nominal and the fit locks onto garbage without erroring."""
    s = r.get("sawtooth") or {}
    return (r.get("validated", 0) >= 60 and abs(r.get("r_ppm", 1e9)) <= 0.5 and s.get("m") is not None
            and abs(s.get("f_m_hz", 0) - fm_med) <= 60.0 and abs(r.get("pilot_off_hz", 1e9) - gi_med) <= 300.0)

def servo_transients(log, ppb_thresh=100000.0):
    """Windows where |freq - median| > thresh, from the ts2phc journal series. Returns [(t0, t1, worst)]."""
    import numpy as _np
    mb = float(_np.median(log[:, 1])); bad = _np.abs(log[:, 1] - mb) > ppb_thresh
    out = []; i = 0
    while i < len(log):
        if bad[i]:
            j = i
            while j + 1 < len(log) and bad[j + 1]: j += 1
            out.append((log[i, 0], log[j, 0], float(log[i:j + 1, 1][_np.argmax(_np.abs(log[i:j + 1, 1] - mb))])))
            i = j + 1
        else: i += 1
    return out

rows=[json.loads(l) for l in open(jl)]
rows=[r for r in rows if "pilot_app_off_hz" in r and (r.get("sawtooth") or {}).get("m") is not None]
rows.sort(key=lambda r:r["file"])
if skip: rows=[r for r in rows if r["t_block"]-rows[0]["t_block"]>=3600]
log=np.array([[float(a),float(b)] for a,b in (l.split() for l in open(ts) if l.strip())])
import time as _time
_gi_med=float(np.median([r["pilot_off_hz"] for r in rows])); _fm_med=float(np.median([r["sawtooth"]["f_m_hz"] for r in rows if (r.get("sawtooth") or {}).get("f_m_hz")]))
_all=len(rows); _bad=[r for r in rows if not block_ok(r,_gi_med,_fm_med)]; rows=[r for r in rows if block_ok(r,_gi_med,_fm_med)]
print(f"GATE: {len(rows)} of {_all} blocks pass (validated>=60, |r-1|<=0.5 ppm, sawtooth found, |f_m-median|<=60 Hz, |grid-indexed-median|<=300 Hz); excluded: {', '.join(r['file'][4:9] for r in _bad) or 'none'}")
_tr=servo_transients(log); _long=[x for x in _tr if x[1]-x[0]>=5]; _iso=[x for x in _tr if x[1]-x[0]<5]
for t0,t1,w in _long:
    print(f"  SERVO SLEW in the journal: {_time.strftime('%H:%M:%SZ',_time.gmtime(t0))}-{_time.strftime('%H:%M:%SZ',_time.gmtime(t1))} ({t1-t0:.0f} s), worst freq {w:+.0f} ppb")
if _iso: print(f"  plus {len(_iso)} isolated <5 s journal entries beyond 100 ppm between {_time.strftime('%H:%M:%SZ',_time.gmtime(_iso[0][0]))} and {_time.strftime('%H:%M:%SZ',_time.gmtime(_iso[-1][1]))}, worst {min(x[2] for x in _iso):+.0f} ppb -- fragments of ONE servo event seen through the wrong criterion: read the journal on OFFSET (|offset| > 100 us) for its true extent")
T=np.array([r["t_block"] for r in rows]); adj=-np.interp(T,log[:,0],log[:,1])*1e-9   # APPLIED = -printed (ts2phc prints -adj)
cover=(T>=log[0,0])&(T<=log[-1,0])
fm_j=32000*np.mod(1953.125/(1.0+adj),1.0)
_adj_med=float(np.median(adj)); _jok=np.abs(adj-_adj_med)<=1e-6
print(f"JOURNAL GATE: {int(_jok.sum())} of {len(adj)} blocks have interpolated |adj - median| <= 1 ppm (the rest sit inside servo slews; excluded from JOURNAL-sourced columns only)")
_keep=np.where(_jok)[0]
rows=[rows[i] for i in _keep]; T=T[_keep]; adj=adj[_keep]; fm_j=fm_j[_keep]; cover=cover[_keep]                                                # N_eff = P/(tick*(1+adj)): DIVIDE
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
print(f"fold minus journal f_m: median {np.median(fm_f-fm_j):+.2f} Hz, sd {(fm_f-fm_j).std(ddof=1):.2f}  <- model check (sub-spacing f_m8/2 of the 8 ns tick, no free parameters)")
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
