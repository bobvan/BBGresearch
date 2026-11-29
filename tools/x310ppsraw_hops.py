"""x310ppsraw_hops -- offline reduction of a DITHERED x310ppsraw record (Caleb, 2026-10-30): per rate, the dither steps where
the PPS spike (Q/B) hops to the next output sample, the mean lag of the output label behind the edge (hop lag - 0.5 sample),
and the fit t = c + N/rate over 12.5 and 6.25 MS/s. c does not depend on the half-sample convention, which is absorbed into N.
  x310ppsraw_hops.py RECORD.npz [...]
"""
import numpy as np, json, sys
NOISE_Q = 0.999      # keep a shot only if its window peak beats this quantile of NOISE-window peaks of the same run and rate
STEP_TOL_NS = 5.0    # hops must sit one sample period apart, to within two dither steps
def reduce(f, keep=None):
    """keep: optional dict, filled {rate: [(dither_ns, peak_index), ...]} with the shots that passed the gate (for figures)."""
    z=np.load(f); meta=json.loads(str(z["meta"])); cond=json.loads(str(z["cond"])); pre=cond["pre_s"]; out={}
    # a BasicRX at --freq 0 puts the real input on Q (B); a WBX through an LO gives a complex spike of arbitrary phase, so use |x|
    mag = "WBX" in cond.get("frontend", ""); print("  component:", "|x| (WBX)" if mag else "Q (BasicRX B)")
    for rate in sorted({m["rate"] for m in meta}, reverse=True):
        pts=[]; n_weak=0; wmax=[]; peaks=[]
        for i,m in enumerate(meta):
            if m["rate"]!=rate: continue
            x=z[f"s{i}"]; q=np.abs(x-np.median(x.real)-1j*np.median(x.imag)) if mag else x.imag-np.median(x.imag); b=(pre+m["dither_s"])*rate
            ib=int(b); k=int(np.argmax(q[ib-50:ib+200]))+ib-50
            # 2026-10-31: at 500 MHz (WBX, low SNR) the wide argmax grabbed NOISE and invented hops at +46/+92/+142 samples.
            # The gate is the EXTREME VALUE of noise over a window of the same length (250 samples), measured from this run's
            # own pre-edge data -- not a fixed sigma: a fixed 6 sigma dropped 35 good BasicRX shots at 6.25 MS/s, whose
            # spike (~6.6 sigma) still beats any noise-window maximum.
            wmax.append([q[j:j+250].max() for j in range(0, max(ib-450, 0), 250)]); peaks.append((m["dither_s"]*1e9, k, q[k]))
        thr = np.quantile(np.concatenate([np.array(w) for w in wmax if len(w)]), NOISE_Q) if any(len(w) for w in wmax) else -np.inf
        for d_, k, v in peaks:
            if v < thr: n_weak += 1; continue
            pts.append((d_, k))
        if keep is not None: keep[rate] = list(pts)
        ks=sorted(set(k for _,k in pts)); X=[]; hs=[]
        steps=sorted(set(d for d,_ in pts))
        for K in ks[1:]:
            # fraction of shots at each step already in sample >= K; the hop is where it crosses 0.5 (linear interpolation)
            fr=np.array([np.mean([kk>=K for d,kk in pts if d==s_]) for s_ in steps]); j=np.where((fr[:-1]<0.5)&(fr[1:]>=0.5))[0]
            if not len(j): continue
            j=j[0]; h=steps[j]+(0.5-fr[j])/(fr[j+1]-fr[j])*(steps[j+1]-steps[j])
            hs.append(round(h,2)); X.append(K-(pre+h*1e-9)*rate)
        if not X: print(f"  {rate/1e6:5.2f}: NO HOP in the sweep -- lag not located"); continue
        per = 1e9 / rate; bad = len(set(k for _, k in pts)) > len(X) + 1 or any(abs((h2 - h1) - per) > 2 * STEP_TOL_NS for h1, h2 in zip(hs, hs[1:]))
        if n_weak: print(f"  {rate/1e6:5.2f}: {n_weak} shot(s) below the {NOISE_Q:g} noise-window peak dropped, {len(pts)} kept")
        if bad: print(f"  {rate/1e6:5.2f}: UNRELIABLE -- peak indices span {len(set(k for _, k in pts))} samples, hops {hs} ns not one sample period ({per:.0f} ns) apart; lag not located"); continue
        x=np.mean(X); out[rate]=(x-0.5)/rate*1e9
        print(f"  {rate/1e6:5.2f}: hops at {hs} ns -> X {[round(v,4) for v in X]}  mean lag {x-0.5:.4f} samp = {out[rate]:.1f} ns")
    if len(out)>=2:
        r=np.array(list(out)); t=np.array([out[k] for k in r]); A=np.c_[np.ones_like(r), 1e9/r]
        (c,N),*_=np.linalg.lstsq(A,t,rcond=None); res=t-A@[c,N]
        print(f"  fit t = c + N/rate over {[k/1e6 for k in r]} MS/s: N {N:.3f} samples  c {c:+.1f} ns  residuals {np.round(res,1)} ns")
    return out
if __name__ == "__main__":
    for f in sys.argv[1:]: print(f.split("/")[-1]); reduce(f)
