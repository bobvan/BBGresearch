#!/usr/bin/env python3
# Versioned 2026-10-06 from the run11/run12/run12b attempt to pin absolute station rates (archive paths are those runs).
"""Absolute station symbol-clock rate from FoB1 BBG0/NESDR1 captures: within-capture PN511 field period in DONGLE
samples, converted to true seconds with the dongle's scale (1+eps) from the HF comb (direct=2, PHC-referenced),
interpolated linearly in time between the HF keep captures bracketing the ATSC capture."""
import os,sys,json,numpy as np
sys.path.insert(0,'/home/bob/git/BBGresearch-survey/tools')
import pn511_core as P, comb_scale as C
A='/home/bob/survey_night_archive/newhat/'
CH=(19,24,33); FIELD_T=P.FIELD_T
# NewHat PHC valid windows (tm2servo good / before the 07:35Z 10-05 excursion)
SETS=[('run11','BBG0',None),('run11','NESDR1',None),('run12','BBG0',None),('run12','NESDR1',None),('run12b','BBG0',1791178497),('run12b','NESDR1',1791178497)]
def walk(c,R):
    mag=np.abs(c); med=np.median(mag); mad=np.median(np.abs(mag-med))*1.4826
    step=FIELD_T*R; k0=int(np.argmax(mag)); j=-int(k0//step); idx=[];sn=[];fi=[]
    while True:
        c0=k0+j*step
        if c0<2: j+=1; continue
        if c0>mag.size-3: break
        lo,hi=max(int(c0-0.25*step),1),min(int(c0+0.25*step),mag.size-2); kk=lo+int(np.argmax(mag[lo:hi]))
        y0,y1,y2=mag[kk-1],mag[kk],mag[kk+1]; den=y0-2*y1+y2; fr=0.5*(y0-y2)/den if den else 0.0
        idx.append(kk+fr); sn.append((mag[kk]-med)/(mad+1e-12)); fi.append(j); j+=1
    return np.array(idx),np.array(sn),np.array(fi,float)
def load(p):
    b=np.fromfile(p,dtype=np.uint8); return ((b[0::2]-127.5)/127.5+1j*(b[1::2]-127.5)/127.5).astype(np.complex128)
out=[]
for run,d,tmax in SETS:
    base=f'{A}{run}/{d}/'
    if not os.path.exists(base+'scan.jsonl'): continue
    caps=[json.loads(l) for l in open(base+'scan.jsonl') if '"kind": "cap"' in l]
    hf=[(r['t'],r) for r in caps if r['label'] in ('HF 5 MHz','HF 10 MHz') and r.get('raw')]
    epsc={}
    def eps_at(t):
        pts=sorted(hf,key=lambda x:abs(x[0]-t))[:4]   # the two HF tunes of this cycle and the nearest neighbour cycle
        es=[]
        for th,r in pts:
            k=r['raw']
            if k not in epsc:
                sc,sp,nl,res=C.comb_scale(load(base+k),r['rate_hz']); epsc[k]=(sc-1 if nl>=10 else np.nan)
            es.append((th,epsc[k]))
        es=[(t_,e) for t_,e in es if e==e]
        if len(es)<2: return np.nan, len(es)
        tt=np.array([e[0] for e in es]); ee=np.array([e[1] for e in es])
        if tt.max()-tt.min()<60: return float(np.mean(ee)),len(es)
        co=np.polyfit(tt,ee,1); return float(np.polyval(co,t)),len(es)
    for r in caps:
        if not r['label'].startswith('ATSC ch') or not r.get('raw'): continue
        n=int(r['label'].split('ch')[1])
        if n not in CH or (tmax and r['t']>tmax): continue
        R=r['rate_hz']; lo=r['fc_hz']; pil=P.channel_edge(n)+309440.559; off=lo-pil
        ref=P.reference(R,lo,pil,[(off-0.45*R,off+0.45*R)])
        idx,sn,fi=walk(P.correlate(load(base+r['raw']),ref),R); g=sn>8
        if g.sum()<20: continue
        co=np.polyfit(fi[g],idx[g],1)
        for _ in range(4):
            res=idx[g]-np.polyval(co,fi[g]); s=np.median(np.abs(res-np.median(res)))*1.4826+1e-9; keep=np.abs(res-np.median(res))<3*s
            co=np.polyfit(fi[g][keep],idx[g][keep],1)
        Ps=co[0]                                   # field period in dongle samples
        e,ne=eps_at(r['t'])
        if e!=e: continue
        T_true=Ps/(R*(1+e)); rate=FIELD_T/T_true-1   # + = station clock FAST
        out.append(dict(run=run,d=d,cyc=r['cyc'],ch=n,t=r['t'],eps_ppb=e*1e9,raw_ppb=(FIELD_T/(Ps/R)-1)*1e9,rate_ppb=rate*1e9,nf=int(g.sum()),ne=ne))
        print(f"{run:6s} {d:6s} cyc{r['cyc']:3d} ch{n}: fields {g.sum():2d} dongle eps {e*1e9:+9.1f} ppb (n={ne})  station rate {rate*1e9:+7.1f} ppb", flush=True)
json.dump(out,open('station_rate.json','w'))
print()
for n in CH:
    v=np.array([o['rate_ppb'] for o in out if o['ch']==n])
    if v.size: print(f"ch{n}: n={v.size}  median {np.median(v):+.1f} ppb  mean {v.mean():+.1f}  sd {v.std(ddof=1) if v.size>1 else float('nan'):.1f}  sem {v.std(ddof=1)/np.sqrt(v.size) if v.size>1 else float('nan'):.1f}")
