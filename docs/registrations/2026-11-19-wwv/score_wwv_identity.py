"""Scores the pre-registered WWV identity rule on one capture.  Written BEFORE the 02:39Z captures (Caleb).
usage: score_wwv_identity.py CAPTURE_DIR      Prints, per 2.5 s piece: UTC second, L and D levels and D's offset, and the
+-500 and +-600 Hz pair levels about D.  The verdict against P1..P5 is made by reading this table with the thresholds in
the pre-registration file; nothing here chooses a threshold after the fact."""
import numpy as np, sys, glob, json
d=sys.argv[1]; fn=glob.glob(d+"/*_rsp.npy")[0]; a=np.load(fn,mmap_mode="r"); fs=2.0e6; fc=10300700.0; N=len(a)
s=json.load(open(glob.glob(d+"/b*.json")[0])); r=s["rx"]["rsp"]; t_start=r["t_post_host"]-r["report"]["received"]/fs
DEC=1000; M=N//DEC; rate=fs/DEC; CH=2000000
def narrow(f_rf):
    z=np.empty(M,complex); fb=f_rf-fc
    for i in range(0,N,CH):
        blk=np.asarray(a[i:i+CH]).astype(np.float32); x=(blk[:,0]+1j*blk[:,1])/32767; t=(np.arange(len(x))+i)/fs
        y=x*np.exp(-2j*np.pi*fb*t); z[i//DEC:i//DEC+len(y)//DEC]=y[:len(y)//DEC*DEC].reshape(-1,DEC).mean(1)
    return z
def spec(z,pad=8):
    n=len(z); w=np.hanning(n); Z=np.fft.fftshift(np.fft.fft(z*w,pad*n))/w.sum(); f=np.fft.fftshift(np.fft.fftfreq(pad*n,1/rate)); return f,20*np.log10(np.abs(Z)+1e-20)
def peak(f,P,lo,hi):
    m=(f>lo)&(f<hi); i=np.argmax(P[m]); return float(f[m][i]),float(P[m][i])
c311=peak(*spec(narrow(311*32000.0)),-20,20); c313=peak(*spec(narrow(313*32000.0)),-20,20)
sc=(c313[0]-c311[0]+64000)/64000; f10=311*32000.0+c311[0]+48000*sc
z=narrow(f10); f,P=spec(z); res=rate/len(z)
L=peak(f,P,-0.02*sc,0.02*sc); m=(np.abs(f)<0.5*sc)&(np.abs(f)>0.03*sc); iD=np.where(m)[0][np.argmax(P[m])]; Dw=(float(f[iD])/sc,float(P[iD]))
print(f"stream start {int(t_start%3600//60):02d}:{t_start%60:06.3f} (host clock); length {N/fs:.1f} s; comb 313 {c313[1]:.1f} dBFS; scale {(sc-1)*1e6:+.3f} ppm; resolution {res:.3f} Hz")
print(f"whole capture: L (within 0.02 Hz of exactly 10 MHz) {L[1]:.1f} dBFS at {L[0]/sc:+.3f} Hz;  D (strongest other within 0.5 Hz) {Dw[1]:.1f} dBFS at {Dw[0]:+.3f} Hz;  floor {np.median(P[np.abs(f)<45]):.1f} dBFS")
tt=np.arange(M)/rate; K=int(2.5*rate)
def pw(off,seg,fD):
    zz=z[seg]*np.exp(-2j*np.pi*(fD+off)*sc*tt[seg]); zc=zz[:len(zz)//1000*1000].reshape(-1,1000); w=np.hanning(1000)
    return 10*np.log10(np.mean(np.abs(np.fft.fft(zc*w,axis=1)[:,[0,1,-1]]).max(1)**2)/w.sum()**2)
print(" UTC second | D offset Hz, level dBFS | +500 -500 | +600 -600 | +100 -100   (dBFS in 2 Hz; pairs about D)")
for k in range(0,M-K+1,K):
    seg=slice(k,k+K); ff,PP=spec(z[seg],16); mm=(np.abs(ff)<0.5*sc); i=np.argmax(PP[mm]); fD=float(ff[mm][i])/sc; sec=(t_start+k/rate)%60
    print(f"   {sec:5.1f}-{(sec+2.5)%60:4.1f} | {fD:+.2f} {PP[mm][i]:6.1f} | {pw(500,seg,fD):6.1f} {pw(-500,seg,fD):6.1f} | {pw(600,seg,fD):6.1f} {pw(-600,seg,fD):6.1f} | {pw(100,seg,fD):6.1f} {pw(-100,seg,fD):6.1f}")
# centre of each pair over the whole capture, for P5
zf,Pf=spec(narrow(f10),4)
