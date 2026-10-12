"""Two-dongle wander test (pre-registered on docs/design/continuous-observation.md, 52058d3).
CMC per field on each dongle (cmc5.load: exact RS, measured-mix pilot, far/relock skipped), 3xMAD gate about a
41-field running median, offset+rate removed per segment (one segment when epochs are off and nothing drops).
Primary: rho5 = zero-lag Pearson corr of 5-s block means on a common host-time grid. Secondary: rho1.
Null: rho with one series shifted by +-60..600 s in 30 s steps. Verdict per the pre-registered table.
Also: each dongle's wander sd and tau_c (consistency check vs run5), and coherence at 1.0 Hz.
usage: wander.py DIR_A DIR_B [T_FROM_UNIX T_TO_UNIX]   (optional window: for checks on other runs only)
Segments whose 1-s block means reach 300 ns are dropped and counted (picker path hops, ~1.02 us at FoB1)."""
import numpy as np, sys
from scipy.signal import coherence, csd, welch
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'cmc5.py')).read().split('res={}')[0])   # load, gate, blocks
W=(float(sys.argv[3]),float(sys.argv[4])) if len(sys.argv)>4 else (-np.inf,np.inf)
def series(d):
    m,S=load(d); T=[];R=[];hops=0
    for s in S:
        k,_=gate(s['t'],s['r']); k&=(s['t']>=W[0])&(s['t']<=W[1])
        if k.sum()<500: continue
        t=s['t'][k]; r=s['r'][k]
        r=r-np.polyval(np.polyfit(t-t[0],r,1),t-t[0])
        if np.abs(blocks(t,r,1.0)[1]).max()>300e-9: hops+=1; continue
        T.append(t); R.append(r)
    print(f"{m['host']}:{m['serial']}: {len(T)} segments used, {hops} dropped for path hops")
    return m,S,T,R
def grid(T,R,B,t0):
    """block means on a common absolute grid of width B starting at t0; NaN where a block is under-filled"""
    t=np.concatenate(T); r=np.concatenate(R); i=((t-t0)//B).astype(int); ok=i>=0; i=i[ok]; r=r[ok]
    n=i.max()+1; s=np.bincount(i,r,n); c=np.bincount(i,None,n); y=np.full(n,np.nan); g=c>0.8*B*41.3
    y[g]=s[g]/c[g]; return y
def corr(a,b):
    k=np.isfinite(a)&np.isfinite(b); 
    if k.sum()<20: return np.nan,0
    x=a[k]-a[k].mean(); y=b[k]-b[k].mean(); return float((x*y).sum()/np.sqrt((x*x).sum()*(y*y).sum())), int(k.sum())
def acf(y,L):
    k=np.isfinite(y); z=np.where(k,y-np.nanmean(y),0.0); out=[]
    for l in range(L+1):
        a=z[:len(z)-l]; b=z[l:]; w=k[:len(k)-l]&k[l:]; out.append((a*b)[w].sum()/max(w.sum(),1))
    out=np.array(out); return out/out[0]
A=series(sys.argv[1]); B=series(sys.argv[2])
names=[f"{x[0]['host']}:{x[0]['serial']}" for x in (A,B)]
t0=max(A[2][0][0],B[2][0][0]); t1=min(A[2][-1][-1],B[2][-1][-1])
print(f"overlap {t1-t0:.0f} s; segments {len(A[1])} / {len(B[1])}")
for nm,(m,S,T,R) in zip(names,(A,B)):
    y1=grid(T,R,1.0,t0); a=acf(y1,60); tc=np.argmax(a<np.exp(-1)) if (a<np.exp(-1)).any() else np.nan
    print(f"  {nm} gain {m['tuner_gain_db']} eps {m.get('dongle_eps_ppm_from_pilot')} ppm: per-field sd {np.concatenate(R).std()*1e9:.1f} ns, "
          f"1-s sd {np.nanstd(y1)*1e9:.1f} ns, 5-s sd {np.nanstd(grid(T,R,5.0,t0))*1e9:.1f} ns, tau_c(1/e of 1-s ACF) {tc} s, "
          f"slips {sum(s['slip'] for s in S)}")
res={}
for Bw in (5.0,1.0):
    ya=grid(A[2],A[3],Bw,t0); yb=grid(B[2],B[3],Bw,t0); n=min(len(ya),len(yb)); ya=ya[:n]; yb=yb[:n]
    r0,N=corr(ya,yb)
    null=[]
    for s in range(60,601,30):
        k=int(round(s/Bw)); null+= [corr(ya[k:],yb[:n-k])[0], corr(ya[:n-k],yb[k:])[0]]
    null=np.array([x for x in null if np.isfinite(x)])
    # Bartlett N_eff for the CI
    L=int(60/Bw); aa=acf(ya,L); ab=acf(yb,L); neff=N/(1+2*np.sum(aa[1:]*ab[1:]))
    z=np.arctanh(r0); se=1/np.sqrt(max(neff-3,1)); ci=np.tanh([z-1.96*se,z+1.96*se])
    print(f"rho{int(Bw)} = {r0:+.3f}  (n {N}, N_eff {neff:.0f}, 95% CI {ci[0]:+.3f}..{ci[1]:+.3f}); "
          f"shifted-lag null: n {null.size}, mean {null.mean():+.3f}, sd {null.std():.3f}, max {null.max():+.3f}, min {null.min():+.3f}")
    res[Bw]=(r0,ci,null)
r0,ci,null=res[5.0]
if r0>=0.6 and r0>null.max(): v="COMMON (>60 % of wander variance shared: upstream of the split or shared host environment)"
elif r0<=0.2 and ci[1]<0.4: v="RECEIVER (each dongle makes its own wander)"
elif 0.2<r0<0.6: v=f"MIXED (shared variance fraction ~ rho5 = {r0:.2f})"
else: v="NO VERDICT (thresholds' side conditions not met; see numbers)"
print("VERDICT (pre-registered rho5 table):",v)
# coherence at 1.0 Hz on a uniform field-rate grid (per-segment detrended residuals, linear interp, gaps zeroed)
fs=41.3; tg=np.arange(t0,t1,1/fs)
def ug(T,R):
    y=np.zeros_like(tg); 
    for t,r in zip(T,R):
        k=(tg>=t[0])&(tg<=t[-1]); y[k]=np.interp(tg[k],t,r)
    return y
ua=ug(A[2],A[3]); ub=ug(B[2],B[3]); nps=int(fs*64)
f,C=coherence(ua,ub,fs=fs,nperseg=nps); f2,Pa=welch(ua,fs=fs,nperseg=nps); _,Pb=welch(ub,fs=fs,nperseg=nps)
i=np.argmin(abs(f-1.0)); band=(f>0.8)&(f<1.2)&(abs(f-1.0)>0.03)
for nm,P in zip(names,(Pa,Pb)):
    print(f"  1.0 Hz line {nm}: {10*np.log10(P[i]/np.median(P[band])):+.1f} dB over the 0.8-1.2 Hz median")
print(f"  coherence at {f[i]:.3f} Hz: {C[i]:.3f}  (0.8-1.2 Hz median {np.median(C[band]):.3f}, 95th pct {np.percentile(C[band],95):.3f})")
