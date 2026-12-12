"""Closed-loop replay with the REAL observation latency: each observation carries the clock's state at CAPTURE time and
reaches the filter LAT seconds later.  kfreplay2.py KF_TRUTH_CSV OBS_CSV [LAT]"""
import numpy as np, sys
src=open("remotekf.py").read(); exec(src[src.index("class KF:"):src.index("def selftest():")])
T=np.array([[float(x) for x in l.split(",")[:7]] for l in open(sys.argv[1]) if l.strip() and not l.startswith("#")]); T=T[T[:,3]==1]
O=[l.strip().split(",") for l in open(sys.argv[2]) if l.strip() and not l.startswith("#")]
O=[(float(p[0]),float(p[1]),float(p[2]),p[3]) for p in O if T[0,0]+20<float(p[0])<T[-1,0]-200]
LAT=float(sys.argv[3]) if len(sys.argv)>3 else 127.0
err=np.array([o[1] for o in O])-np.interp([o[0] for o in O],T[:,0],T[:,1])
g=np.arange(T[0,0],T[-1,0]-60,10.0); D=(np.interp(g+60,T[:,0],T[:,1])-np.interp(g,T[:,0],T[:,1]))/60+np.interp(g+30,T[:,0],T[:,4])
def replay(q,tau,sig,comp,gate=3):
    kf=KF(D[0],q=q,tau=tau,gate=gate); x=0.0; xs=[0.0]; ts=[g[0]]; i=0
    for k in range(len(D)):
        x+=(D[k]-kf.f)*10; t=g[k]+10; kf.predict(t); xs.append(x); ts.append(t)
        while i<len(O) and O[i][0]+LAT<=t:
            xc=np.interp(O[i][0],ts,xs)
            if not comp: kf.hist=[]
            kf.update(O[i][0], xc+err[i], sig if sig else O[i][2]); i+=1
        kf.control()
    a=np.array(xs[30:]); return np.sqrt(np.mean(a**2)), np.abs(a).max()
if __name__=="__main__":
    print(f"{len(O)} observations, error sd {err.std():.0f} ns, latency {LAT:.0f} s")
    print("AS RUN (late observations used as current; stated sigma; q 0.2 tau 300): rms %.0f worst %.0f"%replay(0.2,300,None,False))
    print("carried forward, same settings:                                        rms %.0f worst %.0f"%replay(0.2,300,None,True))
    for sig in (100,150):
        for q,tau in ((0.2,300),(0.1,300),(0.1,150),(0.05,150),(0.05,300),(0.02,300),(0.2,150)):
            r=replay(q,tau,sig,True); print(f"   carried forward, sigma {sig} q {q} tau {tau}: rms {r[0]:.0f} worst {r[1]:.0f}")
