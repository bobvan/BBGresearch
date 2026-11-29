import numpy as np, json, glob, sys, os, time
for dirn in sys.argv[1:]:
    for js in sorted(glob.glob(dirn+'/b0_*_r00[0-9].json')):
        d=json.load(open(js)); r=d['rx']['rsp']; fc=r['fc_readback_hz']; fs=r['conditions']['rate_hz']
        a=np.load(os.path.join(os.path.dirname(js), r['file']), mmap_mode='r'); x=a.reshape(-1,2) if a.ndim==1 else a
        n=min(int(8*fs),len(x)); z=(x[:n,0].astype(np.float64)+1j*x[:n,1].astype(np.float64))/32768.0
        w=np.hanning(n); P=20*np.log10(np.abs(np.fft.fft(z*w))/w.sum()+1e-30); df=fs/n
        def pk(f0,half=3.0):
            k0=int(round((f0-fc)/df)); h=int(half/df); ks=np.arange(k0-h,k0+h+1); return P[ks%n].max()
        hg=[(m,pk(m*16000.0)) for m in (617,619,621,623,625,627,629,631,633)]   # half-grid points m*16 kHz, m odd; 625 = 10.000 MHz
        print(os.path.basename(dirn.rstrip('/'))[:22].ljust(22), time.strftime('%H:%M:%SZ',time.gmtime(d['T_unix'])), " ".join(("[%.1f]" if m==625 else "%.1f") % p for m,p in hg))
