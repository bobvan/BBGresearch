"""x310ppsraw_hops -- offline reduction of a DITHERED x310ppsraw record (Caleb, 2026-10-30): per rate, the dither steps where
the PPS spike (Q/B) hops to the next output sample, the mean lag of the output label behind the edge (hop lag - 0.5 sample),
and the fit t = c + N/rate over 12.5 and 6.25 MS/s. c does not depend on the half-sample convention, which is absorbed into N.
  x310ppsraw_hops.py RECORD.npz [...]
"""
import numpy as np, json, sys
def reduce(f):
    z=np.load(f); meta=json.loads(str(z["meta"])); out={}
    for rate in (12.5e6,6.25e6):
        pts=[]
        for i,m in enumerate(meta):
            if m["rate"]!=rate: continue
            q=z[f"s{i}"].imag; q=q-np.median(q); off=m["dither_s"]; b=(1e-3+off)*rate
            k=int(np.argmax(q[int(b)-50:int(b)+200]))+int(b)-50; pts.append((off*1e9,k))
        pts=sorted(pts); ks=sorted(set(k for _,k in pts)); hops=[]
        for k in ks[1:]:
            lo=max(d for d,kk in pts if kk<k); hi=min(d for d,kk in pts if kk>=k); hops.append((k,0.5*(lo+hi),hi-lo))
        X=[k-((1e-3+h*1e-9)*rate-1e-3*rate)-int(1e-3*rate) for k,h,_ in hops]
        x=np.mean(X); out[rate]=(x-0.5)/rate*1e9
        print(f"  {rate/1e6:5.2f}: hops at {[(round(h,1),round(w,1)) for _,h,w in hops]} ns -> X {[round(v,4) for v in X]}  mean lag {x-0.5:.4f} samp = {out[rate]:.1f} ns")
    d12,d6=out[12.5e6],out[6.25e6]; N=(d6-d12)*1e-9*12.5e6; c=d12-N/12.5e6*1e9
    print(f"  N {N:.3f} samples  c {c:+.1f} ns"); return d12,d6
for f in sys.argv[1:]: print(f.split("/")[-1]); reduce(f)
