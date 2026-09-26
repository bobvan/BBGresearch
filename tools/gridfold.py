#!/usr/bin/env python3
"""Fold a raw block's spectrum modulo the comb spacing and show EVERY 32 kHz-periodic grid at once.

For each 50 Hz phase bin (apparent RF mod 32 kHz) take the MEDIAN over all ~37 periods in the window
(median, never mean: one strong carrier cannot move it). A comb-like grid shows as a peak in this
fold; a second, weaker grid -- e.g. the direct-path comb at the nominal position if the strong one is
an image -- shows as a second peak. Excludes +-25 kHz around the ATSC pilot so it cannot masquerade."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import combrun as cr
COMB=32000.0; NOM=518309440.559
def fold(path, fc=519.0e6, rate=2.4e6, binw=20.0):
    x=np.load(path); P,L,n=cr.zp_spectrum(x); nfft=len(P); binhz=rate/nfft
    f=fc+(np.arange(nfft)-nfft//2)*binhz
    keep=(np.abs(f-NOM)>25e3)&(np.abs(f-fc)<1.15e6)      # exclude pilot neighbourhood and band edges
    fk=f[keep]; Lk=20*np.log10(P[keep]+1e-30)
    rel=fk-fc; per=np.floor(rel/COMB).astype(int); per-=per.min()
    ph=np.mod(rel,COMB); nb=int(COMB/binw); cell=(ph/binw).astype(int)%nb
    npr=per.max()+1
    M=np.full((npr,nb),-np.inf)
    np.maximum.at(M,(per,cell),Lk)                      # MAX within each (period, phase-cell): a line survives
    M[~np.isfinite(M)]=np.nan
    med=np.nanmedian(M,axis=0)                          # MEDIAN across periods: one carrier cannot move it
    # phase is relative to fc here; convert cell centres to apparent-RF-mod-32000 for reporting
    ph_rf=np.mod(fc+ (np.arange(nb)+0.5)*binw, COMB)
    base=np.nanmedian(med); ex=med-base
    order=np.argsort(np.nan_to_num(ex,nan=-1e9))[::-1]
    # merge neighbouring bins into peaks
    peaks=[]
    for b in order:
        if ex[b]<6.0: break
        if all(min(abs(b-q),nb-abs(b-q))>4 for q,_ in peaks): peaks.append((b,ex[b]))
        if len(peaks)>=6: break
    print(f"\n{path.split('/')[-1]}  fold baseline {base:.1f} dB; peaks in the 32 kHz fold (phase = apparent RF mod 32000):")
    for b,e in peaks:
        pr=ph_rf[b]
        tag=('<- received grid (+18050 expected)' if min(abs(pr-18050),COMB-abs(pr-18050))<200 else
             '<- NOMINAL grid: direct-path comb would be here' if min(abs(pr-31963),COMB-abs(pr-31963))<200 else '')
        print(f"   apparent-RF phase {pr:8.0f} Hz   +{e:5.1f} dB over fold baseline   {tag}")
    # absolute levels for the GAIN-STEP test: a replica that bypasses the tuner stays flat as tuner gain moves
    if peaks:
        b0=peaks[0][0]; print(f"   ABS: strongest grid {med[b0]:.1f} dB(P)   fold baseline {base:.1f} dB(P)")
    pw=np.abs(f-NOM)<1e3
    if pw.any(): print(f"   ABS: pilot peak {20*np.log10(P[pw].max()+1e-30):.1f} dB(P)   (same units; compare across gains)")
    for tgt,lbl in ((18050,"received grid"),(31963,"nominal grid (-37 Hz)")):
        d=np.minimum(np.abs(ph_rf-tgt),COMB-np.abs(ph_rf-tgt)); loc=np.nanmax(ex[d<=60])
        print(f"   at {lbl:24s} phase {tgt:6d}: +{loc:.1f} dB over fold baseline")
if __name__=="__main__":
    for p in sys.argv[1:]: fold(p)
