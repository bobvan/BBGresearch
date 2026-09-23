#!/usr/bin/env python3
"""Print the actual (harmonic, frequency) pairs so the fit failure can be SEEN.

ch26 has produced a ~1090 Hz straight-line residual twice, on runs an hour apart, with
line counts, discriminant and pedestal all indistinguishable from ch22 which fits to
0.07 Hz. Two guesses at the cause -- a flipped harmonic, then a captured line -- have both
been wrong. So stop guessing: dump the pairs.
"""
import sys, numpy as np
sys.path.insert(0,"/home/bob"); sys.path.insert(0,"/home/bob/tools")
from radiolock import radio
from rtldirect import Rtl
import combrun as C
import combcompress as cc

RATE, NSAMP, NFFT = 2.4e6, 1<<21, 1<<20
with radio("caleb", "combdiag.py -- dump comb line positions", resource="rtl=BBG0"):
    for tune, name in ((543e6, "ch26 (fails)"), (519e6, "ch22 (works)")):
        r = Rtl(0, rate=RATE, freq=tune, direct=0, gain=22.9)
        try:
            x, rep = r.capture(NSAMP); fc, rate = float(r.freq), float(r.rate)
        finally:
            r.close()
        if x is None or not rep.get("clean"):
            print(f"  {name}: capture not clean"); continue
        Xc = np.fft.fftshift(np.fft.fft(np.asarray(x[:NFFT],dtype=np.complex128)*np.hanning(NFFT)))
        P = 20*np.log10(np.abs(Xc)+1e-20)
        binhz = rate/NFFT
        g = cc.fit_grid(P, fc, rate, NFFT)
        if g is None:
            print(f"  {name}: no coarse grid"); continue
        S,b0,nl,rms = g
        Pz,Lz,nz = C.zp_spectrum(x[:NFFT])
        print(f"\n  === {name}, tune {fc/1e6:.3f} MHz ===")
        print(f"  coarse grid: spacing {S*binhz:.3f} Hz, {nl} lines, resid {rms*binhz:.1f} Hz")
        rows=[]
        for k in range(-20, 21):
            f_pred = fc + (b0 + k*S)*binhz
            if not (fc-0.45*rate < f_pred < fc+0.45*rate): continue
            pk = C.peak_at(Pz,Lz,nz,fc,rate,f_pred,0.10*32000.0)
            if pk is None: continue
            rows.append((k, f_pred, pk["hz"], pk["snr_db"], pk["hz"]-f_pred))
        if len(rows)<8: print("  too few"); continue
        ks=np.array([r[0] for r in rows],float); fs=np.array([r[2] for r in rows])
        A=np.vstack([ks,np.ones(len(ks))]).T
        sl,ic=np.linalg.lstsq(A,fs,rcond=None)[0]
        res=fs-(sl*ks+ic)
        print(f"  fitted spacing from k index: {sl:.3f} Hz   residual rms {res.std():.2f} Hz")
        print(f"  {'k':>4} {'predicted':>14} {'measured':>14} {'meas-pred':>10} {'snr':>6} {'resid':>9}")
        for (k,fp,fm,snr,d),rr in zip(rows,res):
            flag = "  <<<" if abs(rr) > max(3*res.std(),5) else ""
            print(f"  {k:4d} {fp:14.1f} {fm:14.1f} {d:10.1f} {snr:6.1f} {rr:9.1f}{flag}")
