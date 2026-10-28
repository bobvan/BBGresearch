import numpy as np,json,sys,time
T1=float(sys.argv[1]); T2=float(sys.argv[2])
for h in ('NewHat','MadHat'):
    d=f'r5_{h}/'; m=json.load(open(d+'meta.json'))
    C=[json.loads(l) for l in open(d+'chunks.jsonl')]; n0=np.array([c['n0'] for c in C]); th=np.array([c['t'] for c in C])
    F=[json.loads(l) for l in open(d+'fields.jsonl')]
    g=np.array([f['g'] for f in F]); s=np.array([f.get('s',np.nan) for f in F],float)
    L=np.fromfile(d+'fields.c64',np.complex64).reshape(-1,17); n=min(len(L),len(g)); g=g[:n]; s=s[:n]; L=L[:n]
    pk=np.abs(L).max(1)
    t=np.interp(g,n0,th); far=np.array([f.get('far',0) or 0 for f in F[:n]]); k=(t>T1)&(t<T2)&(far==0)
    ph=(t[k]-0.05)%1.0; first=ph<0.5
    for nm,v in (('corr peak |c|',20*np.log10(pk[k])),('s',s[k])):
        # remove slow variation: subtract 41-field running median
        from numpy.lib.stride_tricks import sliding_window_view as sw
        vm=v-np.median(sw(np.pad(v,20,mode='edge'),41),axis=1)
        step=vm[first].mean()-vm[~first].mean(); se=vm.std()*np.sqrt(1/first.sum()+1/(~first).sum())
        print(f"{h} {nm:14s} step first-minus-second half {step:+.4f} (se {se:.4f}) {'dB' if 'peak' in nm else ''}")
    # chunk-level ADC rms / peak, fold on chunk centre phase (0.512 s chunks average half a period -> attenuated)
    CH=m['CHUNK']/m['FS']; tc=th; kk=(tc>T1)&(tc<T2)&np.array([c.get('mode','uhf')=='uhf' for c in C])
    for key in ('rms','peak'):
        v=np.array([c.get(key,np.nan) for c in C],float)[kk]; v=20*np.log10(v); v=v-np.convolve(v,np.ones(21)/21,'same')
        ph=(tc[kk]-CH/2-0.05)%1.0; a=(ph<0.25)|(ph>=0.75)   # chunk centred in first half vs second half
        cen=(tc[kk]-CH/2-0.05+CH/2)%1.0; f1=(cen>0.0)&(cen<0.5)
        print(f"{h} chunk {key:4s} (0.512 s avg) step {v[f1].mean()-v[~f1].mean():+.4f} dB (se {v.std()*np.sqrt(1/f1.sum()+1/(~f1).sum()):.4f})")
