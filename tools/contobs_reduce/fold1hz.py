import numpy as np,json,sys
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'cmc5.py')).read().split('res={}')[0])
T1=float(sys.argv[1]); T2=float(sys.argv[2])
for h in ('NewHat','MadHat'):
    d=f'r5_{h}/'; m=json.load(open(d+'meta.json')); FS=m['FS']; CH=m['CHUNK']
    C=[json.loads(l) for l in open(d+'chunks.jsonl')]; n0=np.array([c['n0'] for c in C]); th=np.array([c['t'] for c in C])
    _,S=load(d); T=[];R=[]
    for s in S:
        k,_=gate(s['t'],s['r']); k&=(s['t']>T1)&(s['t']<T2)
        if k.sum()<500: continue
        t=s['t'][k]; r=s['r'][k]; r=r-np.polyval(np.polyfit(t-t[0],r,1),t-t[0]); T.append(t); R.append(r)
    t=np.concatenate(T); r=np.concatenate(R); g=np.interp(t,th,n0)
    ci=np.searchsorted(n0,g,side='right')-1; chph=(g-n0[ci])/CH
    print(h,'CHUNK',CH,'samples =',CH/FS,'s')
    for name,ph in (('chunk phase',chph%1.0),('UTC-second phase',t%1.0)):
        b=(ph*20).astype(int)%20; mu=np.bincount(b,r,20)/np.bincount(b,None,20); se=r.std()/np.sqrt(len(r)/20)
        print(f"  {name:17s} fold ns: "+' '.join(f'{x*1e9:+5.1f}' for x in mu), f" pk-pk {np.ptp(mu)*1e9:.1f} (bin se {se*1e9:.2f})")
