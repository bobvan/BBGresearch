"""Caleb's test 2: place the 1 Hz code step's edges against SDP0's PPS edges in the SAME sample count.
1. Each run5 epoch raw (HF 30.048 MHz, .u8 interleaved IQ) -> envelope power in 0.25 ms bins, folded on 1 s,
   fitted with a 50 %-duty square -> the sample index of the SDP0 transition, and which half is HIGH.
2. Fit transitions across epochs: E = E0 + m*P (P = samples per true second; dongle eps enters here).
3. Fold the UHF per-field CMC on that phase and fit a square edge -> code-step edge offset from SDP0's edge, in ms.
   Coincident (~0 ms) -> SDP0. Offset by SDP0's own lead/lag on UTC -> a PPS at :000 (the GNSS PPS on SDP2).
usage: ppsedge.py RUNDIR EPOCHDIR T_FROM T_TO"""
import numpy as np,json,sys,glob,os
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'cmc5.py')).read().split('res={}')[0])
run,edir,T1,T2=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4])
m=json.load(open(os.path.join(run,'meta.json'))); FS=int(m['FS']); CH=m['CHUNK']; B=128; NB=FS//B   # 16000 bins/s (62.5 us)
def sqfit(y):
    """two-level 50 % square on a periodic profile y (len N, N even): returns (phi, high_first, contrast, sse_ratio)"""
    N=len(y); H=N//2; c=np.cumsum(np.r_[y,y]); best=None
    for p in range(N):
        a=(c[p+H-1]-(c[p-1] if p else 0))/H; b=(y.sum()-a*H)/H
        sse=((y-np.where(((np.arange(N)-p)%N)<H,a,b))**2).sum()
        if best is None or sse<best[0]: best=(sse,p,a,b)
    sse,p,a,b=best; return p,a>b,a-b,sse/((y-y.mean())**2).sum()
files=sorted(glob.glob(os.path.join(edir,'*.u8'))); n0s=np.array([int(os.path.basename(f)[:-3]) for f in files])
groups=np.split(np.arange(len(files)),np.where(np.diff(n0s)!=CH)[0]+1)
E=[]
for gi in groups:
    x=np.concatenate([np.fromfile(files[i],np.uint8).astype(np.float32)-127.5 for i in gi])
    p=(x[0::2]**2+x[1::2]**2); start=n0s[gi[0]]; nb=p.size//B; env=p[:nb*B].reshape(nb,B).mean(1)
    k=nb//NB*NB; prof=env[:k].reshape(-1,NB).mean(0)                    # fold on nominal 1 s (eps*7 s ~ 20 us, ignored)
    ph,hf,con,r=sqfit(prof)
    rise_bin=ph if hf else (ph+NB//2)%NB                                  # the HIGH half starts at the rising edge
    e=start+rise_bin*B+B//2; E.append(e)
    print(f"epoch n0 {start}: {len(gi)} chunks, rising edge at sample {e} (mod FS {e%FS}), contrast {10*np.log10(1+con/prof.mean()):+.2f} dB, resid/var {r:.3f}")
E=np.array(E,float); m_=np.round((E-E[0])/FS); P,E0=np.polyfit(m_,E,1); res=E-(E0+P*m_)
print(f"P = {P:.3f} samples/s -> dongle scale {(P/FS-1)*1e6:+.3f} ppm; edge-fit residuals (us): "+' '.join(f'{x/FS*1e6:+.1f}' for x in res))
_,S=load(run); G=[];R=[]
for s in S:
    k,_=gate(s['t'],s['r']); k&=(s['t']>T1)&(s['t']<T2)
    if k.sum()<500: continue
    t=s['t'][k]; r=s['r'][k]; r=r-np.polyval(np.polyfit(t-t[0],r,1),t-t[0])
    C=[json.loads(l) for l in open(os.path.join(run,'chunks.jsonl'))] if not G else C
    n0=np.array([c['n0'] for c in C]); th=np.array([c['t'] for c in C]); G.append(np.interp(t,th,n0)); R.append(r)
# host->sample interpolation is ms-coarse; refine with the field sample indices themselves
F=[json.loads(l) for l in open(os.path.join(run,'fields.jsonl'))]; gf=np.array([f['g'] for f in F])
g=np.concatenate(G); r=np.concatenate(R); g=gf[np.clip(np.searchsorted(gf,g),0,gf.size-1)]   # snap to the field's own g
phase=((g-E0)/P)%1.0
nb=10000; b=(phase*nb).astype(int)%nb; prof=np.bincount(b,r,nb)/np.maximum(np.bincount(b,None,nb),1)
ph,hf,con,rr=sqfit(prof); step_edge_ms=(ph if hf else (ph+nb//2)%nb)/nb*1e3
off=((step_edge_ms+500)%1000)-500
print(f"code step: {con*1e9:+.2f} ns (first-half-high={hf}); its 'high-start' edge sits {off:+.2f} ms from SDP0's rising edge "
      f"(the other edge at {((off+500+500)%1000)-500:+.2f}); resolution 0.5 ms bins")
