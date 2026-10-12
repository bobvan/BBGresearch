import numpy as np,sys
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'cmc5.py')).read().split('res={}')[0])
w=open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'wander.py')).read().split('A=series(sys.argv[1])')[0]
w='\n'.join(l for l in w.splitlines() if not l.startswith('exec('))
sys.argv=['x','a','b']; exec(w)
A=series('w1/BBG2'); B=series('w1/NANO1')
t0=max(A[2][0][0],B[2][0][0]); t1=min(A[2][-1][-1],B[2][-1][-1])
def chop(T,R,P):
    t=np.concatenate(T); r=np.concatenate(R); TT=[];RR=[]
    for a in np.arange(t0,t1-P/2,P):
        k=(t>=a)&(t<a+P)
        if k.sum()<500: continue
        tt=t[k]; rr=r[k]-np.polyval(np.polyfit(t[k]-a,r[k],1),t[k]-a); TT.append(tt); RR.append(rr)
    return TT,RR
for P in (4200,300,60):
    TA,RA=chop(A[2],A[3],P); TB,RB=chop(B[2],B[3],P)
    out=[]
    for Bw in (5.0,1.0):
        ya=grid(TA,RA,Bw,t0); yb=grid(TB,RB,Bw,t0); n=min(len(ya),len(yb)); ya=ya[:n]; yb=yb[:n]; r0,N=corr(ya,yb)
        k=np.isfinite(ya)&np.isfinite(yb); dd=(ya-yb)[k]
        out.append(f"rho{int(Bw)} {r0:+.3f} (sd A {np.nanstd(ya)*1e9:5.1f}, B {np.nanstd(yb)*1e9:5.1f}, sd(A-B) {dd.std()*1e9:5.1f} ns)")
    y1=grid(TA,RA,1.0,t0); a=acf(y1,120); tc=np.argmax(a<np.exp(-1))
    print(f"detrend per {P:4d} s: tau_c(BBG2) {tc} s | "+' | '.join(out))
