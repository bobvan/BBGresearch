"""Code-minus-carrier (CMC) for contobs run5+ on one or two hosts.
Per UHF segment (between HF epochs and drops): field time error x_f vs the nominal field grid, pilot time
x_p = -phi/(2 pi f_pilot) with the measured mix added back, CMC = x_f - x_p (dongle clock cancels).
The pilot cycle count is lost at every epoch, so each segment carries its own CMC offset; rates are absolute.
usage: cmc5.py DIR [DIR2]"""
import numpy as np, json, sys
from numpy.lib.stride_tricks import sliding_window_view as sw
RS=4.5e6*684/286; TF=313*832/RS
def jl(p): return [json.loads(l) for l in open(p)]
def load(d, margin_s=1.0):
    d=d.rstrip('/')+'/'; m=json.load(open(d+'meta.json')); FS=m['FS']; DEC=m['DEC']; nom=m['pilot_nominal_hz']
    dmix=m['pilot_mix_hz']-m['pilot_mix_nominal_hz']
    p=np.memmap(d+'pilot.c64',np.complex64,'r'); C=jl(d+'chunks.jsonl'); E=jl(d+'events.jsonl')
    n0=np.array([c['n0'] for c in C]); th=np.array([c['t'] for c in C]); mode=np.array([c.get('mode','uhf') for c in C])
    # contiguous uhf chunk runs, broken at drops
    drops=set(e['n0'] for e in E if e['ev']=='drop')
    segs=[]; cur=None
    for i in range(len(C)):
        brk = mode[i]!='uhf' or n0[i] in drops
        if brk:
            if cur is not None: segs.append(cur); cur=None
            if mode[i]=='uhf': cur=[i,i]
        else:
            cur = [i,i] if cur is None else [cur[0],i]
    if cur is not None: segs.append(cur)
    F=jl(d+'fields.jsonl'); g=np.array([f['g'] for f in F]); far=np.array([f.get('far',0) for f in F]); rel=np.array([f.get('relock',0) for f in F])
    Tn=TF*FS; out=[]
    for a,b in segs:
        lo=n0[a]+margin_s*FS; hi=n0[b]+m['CHUNK']-margin_s*FS
        if hi-lo<30*FS: continue
        sel=(g>lo)&(g<hi)&(far==0)&(rel==0); gg=g[sel]
        if gg.size<500: continue
        i0=int(lo//DEC); i1=int(hi//DEC); pp=np.asarray(p[i0:i1]).astype(np.complex128)
        npi=(np.arange(i0,i1)+0.5)*DEC
        ph=np.unwrap(np.angle(pp)) + 2*np.pi*dmix*npi/FS   # back to phase relative to the NOMINAL mix
        k=np.r_[0,np.cumsum(np.round(np.diff(gg)/Tn))]; xf=(gg-gg[0]-k*Tn)/FS   # count fields incrementally: a single round() wraps once eps*T > half a field (13 ms at -3.15 ppm over 4124 s)
        xp=np.interp(gg,npi,-ph/(2*np.pi*nom)); r=xf-xp
        th_g=np.interp(gg,n0,th)                           # host time (ms-level) for cross-site alignment
        dp=np.diff(ph); slip=int((np.abs(dp-np.median(dp))>np.pi/2).sum())
        A=np.abs(pp); W=max(1,int(0.05*FS/DEC))   # fade = deepest 50-ms RMS envelope, never a single-sample minimum
        E=np.sqrt(np.convolve(A**2,np.ones(W)/W,'valid')); fade=float(20*np.log10(E.min()/np.median(E)))
        out.append(dict(t=th_g, r=r, xp=xp, n=gg.size, slip=slip, fade=fade, seg=(a,b)))
    return m, out
def gate(t,r):
    c=np.polyfit(t-t[0],r,1); res=r-np.polyval(c,t-t[0])
    med=np.median(sw(np.pad(res,20,mode='edge'),41),axis=1); dev=res-med; mad=1.4826*np.median(np.abs(dev))
    k=np.abs(dev)<3*mad; return k, c[0]
def blocks(t,r,T):
    t0=t[0]; idx=((t-t0)//T).astype(int); n=idx.max()+1
    s=np.bincount(idx,r,n); c=np.bincount(idx,None,n); ok=c>0.5*T*41.3*0.8
    return (t0+(np.arange(n)+0.5)*T)[ok], (s/np.maximum(c,1))[ok]
res={}
for d in sys.argv[1:]:
    m,S=load(d); h=m['host']
    rates=[];tt=[];rr=[];kept=0;tot=0;slips=0;fades=[]
    for s in S:
        k,rate=gate(s['t'],s['r']); rates.append((s['t'][0],rate*1e9)); kept+=k.sum(); tot+=k.size; slips+=s['slip']; fades.append(s['fade'])
        t=s['t'][k]; r=s['r'][k]; r=r-np.polyval(np.polyfit(t-t[0],r,1),t-t[0])   # offset + rate per segment
        tt.append(t); rr.append(r)
    R=np.array(rates)
    print(f"== {h} {m['serial']} gain {m['tuner_gain_db']} eps {m.get('dongle_eps_ppm_from_pilot')} ppm: {len(S)} UHF segments, {tot} fields, kept {kept/tot*100:.1f}% (3xMAD), pilot phase jumps >pi/2 {slips} (not confirmed slips), worst 50-ms fade {min(fades):.1f} dB")
    print(f"   CMC rate per segment: median {np.median(R[:,1]):.2f} ppb, sd {R[:,1].std():.2f}, Allan(300 s seg) {np.sqrt(0.5*np.mean(np.diff(R[:,1])**2)):.2f} ppb")
    allr=np.concatenate(rr); print(f"   within-segment CMC (offset+rate removed per segment): per-field sd {allr.std()*1e9:.1f} ns")
    for T in (1,10,30,100):
        sds=[blocks(t,r,T)[1] for t,r in zip(tt,rr)]; sds=np.concatenate([x for x in sds if x.size>2])
        print(f"   sd of {T:3d}-s means {sds.std()*1e9:6.2f} ns")
    res[h]=(tt,rr,R)
if len(res)==2:
    (h1,(t1,r1,R1)),(h2,(t2,r2,R2))=res.items()
    # 10-s block means on a common host-time grid, compare within overlaps
    for T in (1,10,30):
        b1=[blocks(t,r,T) for t,r in zip(t1,r1)]; b2=[blocks(t,r,T) for t,r in zip(t2,r2)]
        X=[];Y=[]
        for ta,ya in b1:
            for tb,yb in b2:
                lo=max(ta[0],tb[0]); hi=min(ta[-1],tb[-1])
                if hi-lo<5*T: continue
                ia=np.round((ta-lo)/T).astype(int); ib=np.round((tb-lo)/T).astype(int)
                common=np.intersect1d(ia[(ta>=lo-T/2)&(ta<=hi+T/2)],ib[(tb>=lo-T/2)&(tb<=hi+T/2)])
                if common.size<10: continue
                xa=np.array([ya[ia==c][0] for c in common]); xb=np.array([yb[ib==c][0] for c in common])
                xa-=xa.mean(); xb-=xb.mean(); X.append(xa); Y.append(xb)
        if not X: print(f"== cross-site {T}-s blocks: no overlap long enough"); continue
        X=np.concatenate(X); Y=np.concatenate(Y)
        print(f"== cross-site {T}-s blocks: n {X.size}  corr {np.corrcoef(X,Y)[0,1]:+.3f}  sd {h1} {X.std()*1e9:.2f} {h2} {Y.std()*1e9:.2f}  sd(diff) {(X-Y).std()*1e9:.2f} ns")
    ta=R1[:,0]; tb=R2[:,0]; ib=np.searchsorted(tb,ta); 
    pr=[(R1[i,1],R2[j,1]) for i,j in enumerate(ib) if j<len(tb) and abs(tb[j]-ta[i])<60]
    if len(pr)>3:
        pr=np.array(pr); print(f"== segment CMC rates paired (n {len(pr)}): corr {np.corrcoef(pr.T)[0,1]:+.3f}, mean diff {np.mean(pr[:,0]-pr[:,1]):+.2f} ppb, sd diff {np.std(pr[:,0]-pr[:,1]):.2f}")
