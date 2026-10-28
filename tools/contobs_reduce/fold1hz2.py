import numpy as np,json,sys
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'cmc5.py')).read().split('res={}')[0])
T1=float(sys.argv[1]); T2=float(sys.argv[2])
for h in ('NewHat','MadHat'):
    d=f'r5_{h}/'; _,S=load(d); out={'cmc':[], 'code x_f':[], 'pilot x_p':[]}; P=[]
    for s in S:
        k,_=gate(s['t'],s['r']); k&=(s['t']>T1)&(s['t']<T2)
        if k.sum()<500: continue
        t=s['t'][k]; dt=t-t[0]
        for nm,v in (('cmc',s['r'][k]),('code x_f',(s['r']+s['xp'])[k]),('pilot x_p',s['xp'][k])):
            c=np.polyfit(dt,v,3); out[nm].append(v-np.polyval(c,dt))   # cubic: x_p carries dongle-clock curvature
        P.append(t%1.0)
    ph=np.concatenate(P); b=(ph*20).astype(int)%20
    print(h)
    for nm,v in out.items():
        v=np.concatenate(v); mu=np.bincount(b,v,20)/np.bincount(b,None,20)
        hi=mu[1:11].mean(); lo=np.r_[mu[12:],mu[:0]].mean()
        print(f"  {nm:10s} "+' '.join(f'{x*1e9:+5.1f}' for x in mu), f" step(0.05-0.55 minus 0.6-1.0) {(hi-lo)*1e9:+.2f} ns")
