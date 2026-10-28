import numpy as np,json,sys
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'cmc5.py')).read().split('res={}')[0])
T1=float(sys.argv[1]); T2=float(sys.argv[2])
for h in ('NewHat','MadHat'):
    d=f'r5_{h}/'; m=json.load(open(d+'meta.json')); FS=m['FS']
    C=[json.loads(l) for l in open(d+'chunks.jsonl')]; n0=np.array([c['n0'] for c in C]); th=np.array([c['t'] for c in C])
    # host-time quality: residual of chunk t against a straight line in n0, per 1 h
    k=(th>T1)&(th<T2); c=np.polyfit(n0[k],th[k],1); res=(th[k]-np.polyval(c,n0[k]))*1e3
    print(h, f"chunk host-time residual vs sample count: sd {res.std():.2f} ms, p5 {np.percentile(res,5):.2f} p95 {np.percentile(res,95):.2f} ms")
    F=[json.loads(l) for l in open(d+'fields.jsonl')]; g=np.array([f['g'] for f in F])
    L=np.fromfile(d+'fields.c64',np.complex64).reshape(-1,17); n=min(len(L),len(g)); pkdb=20*np.log10(np.abs(L[:n]).max(1)); g=g[:n]
    _,S=load(d); X=[];Y=[]
    for s in S:
        kk,_=gate(s['t'],s['r']); kk&=(s['t']>T1)&(s['t']<T2)
        if kk.sum()<500: continue
        t=s['t'][kk]; r=s['r'][kk]; r=r-np.polyval(np.polyfit(t-t[0],r,1),t-t[0])
        gg=np.interp(t,th,n0); a=np.interp(gg,g,pkdb); a=a-a.mean()
        tb,rb=blocks(t,r,1.0); _,ab=blocks(t,a,1.0); X.append(ab); Y.append(rb)
    X=np.concatenate(X); Y=np.concatenate(Y); sl=np.polyfit(X,Y,1)[0]
    print(f"   1-s blocks: code vs corr-peak dB slope {sl*1e9:+.1f} ns/dB, corr {np.corrcoef(X,Y)[0,1]:+.3f}, peak-dB sd {X.std():.3f}")
