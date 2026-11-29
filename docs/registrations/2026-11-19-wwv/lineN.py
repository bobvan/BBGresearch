import numpy as np, json, glob, sys, os, time
FC0=float(os.environ.get("FC0","10e6")); H0=int(round(FC0/32000.0))|1
if H0*32000.0>FC0: H0-=2
def interp(a,b,c): return 0.5*(a-c)/(a-2*b+c)
for dirn in sys.argv[1:]:
    for js in sorted(glob.glob(dirn+'/b0_*_r00[0-9].json')):
        d=json.load(open(js)); r=d['rx']['rsp']; fc=r['fc_readback_hz']; fs=r['conditions']['rate_hz']
        a=np.load(os.path.join(os.path.dirname(js), r['file']), mmap_mode='r'); x=a.reshape(-1,2) if a.ndim==1 else a
        n=min(int(8*fs),len(x)); z=(x[:n,0].astype(np.float64)+1j*x[:n,1].astype(np.float64))/32768.0
        w=np.hanning(n); A=np.abs(np.fft.fft(z*w))/w.sum(); P=20*np.log10(A+1e-30); df=fs/n
        def pk(f0,half):
            k0=int(round((f0-fc)/df)); h=int(half/df); ks=np.arange(k0-h,k0+h+1); i=int(ks[np.argmax(P[ks%n])])
            return fc+(i+interp(P[(i-1)%n],P[i%n],P[(i+1)%n]))*df, P[i%n]
        ns=[];fa=[];lv=[]
        for h in range(H0-14,H0+18,2):
            f,p=pk(h*32000.0,300); ns.append(h); fa.append(f); lv.append(p)
        ns=np.array(ns);fa=np.array(fa); M=np.vstack([ns*32000.0,np.ones(len(ns))]).T
        for _ in range(3):
            co=np.linalg.lstsq(M,fa,rcond=None)[0]; res=fa-M@co; keep=np.abs(res)<3*max(np.median(np.abs(res))*1.4826,1e-4); M,fa=M[keep],fa[keep]
        k0=int(round((FC0*co[0]+co[1]-fc)/df)); h=int(200/df); ks=np.arange(k0-h,k0+h+1); seg=P[ks%n]
        kk=np.arange(int(round(((FC0-1e4)-fc)/df)),int(round(((FC0+1e4)-fc)/df))); med=np.median(P[kk%n])
        got=[]
        for i in np.argsort(seg)[::-1]:
            f=((fc+ks[i]*df)-co[1])/co[0]-FC0
            if all(abs(f-g[0])>2 for g in got): got.append((f,seg[i]))
            if len(got)==5: break
        print("%s comb@H0+2 %.1f dBFS floor %.1f | " % (time.strftime('%H:%M:%SZ',time.gmtime(d['T_unix'])), lv[8], med) + "  ".join("%+.2f Hz %.1f" % g for g in got))
