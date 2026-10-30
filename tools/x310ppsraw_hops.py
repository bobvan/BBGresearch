"""x310ppsraw_hops -- offline reduction of a DITHERED x310ppsraw record (Caleb, 2026-10-30): per rate, the dither steps where
the PPS spike (Q/B) hops to the next output sample, the mean lag of the output label behind the edge (hop lag - 0.5 sample),
and the fit t = c + N/rate over 12.5 and 6.25 MS/s. c does not depend on the half-sample convention, which is absorbed into N.
  x310ppsraw_hops.py RECORD.npz [...]
"""
import numpy as np, json, sys
def reduce(f):
    z=np.load(f); meta=json.loads(str(z["meta"])); cond=json.loads(str(z["cond"])); pre=cond["pre_s"]; out={}
    # a BasicRX at --freq 0 puts the real input on Q (B); a WBX through an LO gives a complex spike of arbitrary phase, so use |x|
    mag = "WBX" in cond.get("frontend", ""); print("  component:", "|x| (WBX)" if mag else "Q (BasicRX B)")
    for rate in sorted({m["rate"] for m in meta}, reverse=True):
        pts=[]
        for i,m in enumerate(meta):
            if m["rate"]!=rate: continue
            x=z[f"s{i}"]; q=np.abs(x-np.median(x.real)-1j*np.median(x.imag)) if mag else x.imag-np.median(x.imag); b=(pre+m["dither_s"])*rate
            k=int(np.argmax(q[int(b)-50:int(b)+200]))+int(b)-50; pts.append((m["dither_s"]*1e9,k))
        ks=sorted(set(k for _,k in pts)); X=[]; hs=[]
        steps=sorted(set(d for d,_ in pts))
        for K in ks[1:]:
            # fraction of shots at each step already in sample >= K; the hop is where it crosses 0.5 (linear interpolation)
            fr=np.array([np.mean([kk>=K for d,kk in pts if d==s_]) for s_ in steps]); j=np.where((fr[:-1]<0.5)&(fr[1:]>=0.5))[0]
            if not len(j): continue
            j=j[0]; h=steps[j]+(0.5-fr[j])/(fr[j+1]-fr[j])*(steps[j+1]-steps[j])
            hs.append(round(h,2)); X.append(K-(pre+h*1e-9)*rate)
        if not X: print(f"  {rate/1e6:5.2f}: NO HOP in the sweep -- lag not located"); continue
        x=np.mean(X); out[rate]=(x-0.5)/rate*1e9
        print(f"  {rate/1e6:5.2f}: hops at {hs} ns -> X {[round(v,4) for v in X]}  mean lag {x-0.5:.4f} samp = {out[rate]:.1f} ns")
    if len(out)>=2:
        r=np.array(list(out)); t=np.array([out[k] for k in r]); A=np.c_[np.ones_like(r), 1e9/r]
        (c,N),*_=np.linalg.lstsq(A,t,rcond=None); res=t-A@[c,N]
        print(f"  fit t = c + N/rate over {[k/1e6 for k in r]} MS/s: N {N:.3f} samples  c {c:+.1f} ns  residuals {np.round(res,1)} ns")
    return out
if __name__ == "__main__":
    for f in sys.argv[1:]: print(f.split("/")[-1]); reduce(f)
