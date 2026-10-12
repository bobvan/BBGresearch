import numpy as np,json,time
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'cmc5.py')).read().split('res={}')[0])
for h in ('MadHat','NewHat'):
    d=f'r5_{h}/'
    C=[json.loads(l) for l in open(d+'chunks.jsonl')]; n0=np.array([c['n0'] for c in C]); th=np.array([c['t'] for c in C])
    F=[json.loads(l) for l in open(d+'fields.jsonl')]; gf=np.array([f['g'] for f in F])
    L=np.abs(np.fromfile(d+'fields.c64',np.complex64).reshape(-1,17)); n=min(len(L),len(gf)); L=L[:n]; gf=gf[:n]
    _,S=load(d); XB=[];RB=[];LB=[];TB=[]
    for s in S:
        if time.gmtime(s['t'][0]).tm_hour>=12: continue
        k,_=gate(s['t'],s['r']); t=s['t'][k]; r=s['r'][k]; r=r-np.polyval(np.polyfit(t-t[0],r,1),t-t[0])
        if np.abs(blocks(t,r,1.0)[1]).max()>300e-9: continue
        i=np.clip(np.searchsorted(gf,np.interp(t,th,n0)),0,n-1); Li=L[i]/np.median(L[i].max(1))
        x=20*np.log10(L[i].max(1)); x-=x.mean(); Li=Li-Li.mean(0)
        tb,rb=blocks(t,r,1.0); _,xb=blocks(t,x,1.0); lb=np.array([blocks(t,Li[:,j],1.0)[1] for j in range(17)]).T
        TB.append(tb); RB.append(rb); XB.append(xb); LB.append(lb)
    t=np.concatenate(TB); r=np.concatenate(RB); x=np.concatenate(XB); Lb=np.concatenate(LB)
    half=t<np.median(t)
    for a,b,nm in ((half,~half,'fit 1st, test 2nd'),(~half,half,'fit 2nd, test 1st')):
        sl,ic=np.polyfit(x[a],r[a],1); res=r[b]-(sl*x[b])
        print(f"{h} {nm}: slope {sl*1e9:+.1f} ns/dB; test 1-s sd {r[b].std()*1e9:.1f} -> {res.std()*1e9:.1f} ns ({(1-res.var()/r[b].var())*100:.0f} % var removed)")
    nat=np.array([np.polyfit(x,Lb[:,j],1)[0] for j in range(17)])
    print(f"{h} natural lag profile per dB (1-s blocks, x1e-3):", ' '.join(f'{v*1e3:+6.1f}' for v in nat))
