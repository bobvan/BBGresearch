#!/usr/bin/env python3
"""Fold the power of a KiwiSDR IQ .wav at Loran group repetition intervals: is a Loran chain on the air?

Usage: loranfold.py capture.wav [control.wav ...].  Reads files only; touches no hardware.  A real chain gives a fold
contrast at its own GRI, none at rival GRIs, and a train of pulses 1 ms apart in the folded profile.  Hardy, 2026-11-27.
"""
import sys, numpy as np, wave
def load(fn):
    w=wave.open(fn); fs=w.getframerate(); n=w.getnframes(); ch=w.getnchannels()
    a=np.frombuffer(w.readframes(n),dtype='<i2').astype(float).reshape(-1,ch)
    return fs, a[:,0]+1j*a[:,1]
def fold(p, fs, T, nb=None):
    # fold power at period T (s) into bins of 1 sample; fractional index
    t=np.arange(len(p))/fs
    ph=(t % T)/T
    nb=nb or int(round(T*fs))
    idx=np.minimum((ph*nb).astype(int),nb-1)
    s=np.bincount(idx,weights=p,minlength=nb); c=np.bincount(idx,minlength=nb)
    return s/np.maximum(c,1)
for fn in sys.argv[1:]:
    fs,x=load(fn)
    print(fn,'fs',fs,'dur %.1f s'%(len(x)/fs),'peak',np.abs(x).max(),'rms %.1f'%np.sqrt((np.abs(x)**2).mean()))
    p=np.abs(x)**2
    for name,T in [('6731 Anthorn',0.06731),('rival 6500',0.0650),('rival 7001',0.07001),('rival 7499',0.07499),('rival 6000',0.0600),('rival 9960',0.0996)]:
        f=fold(p,fs,T)
        print('  %-14s fold max/median %.2f dB  (bins %d)'%(name,10*np.log10(f.max()/np.median(f)),len(f)))
    # scan period around 67.31 ms for the best fold contrast
    best=max(((10*np.log10((lambda f:f.max()/np.median(f))(fold(p,fs,T))),T) for T in np.arange(0.0672,0.0674,2e-7)))
    print('  best period near 6731: %.5f ms  contrast %.2f dB'%(best[1]*1e3,best[0]))
    f=fold(p,fs,best[1]); k=np.argmax(f); nb=len(f)
    prof=np.roll(f,-k+int(0.002*fs))[:int(0.014*fs)]
    print('  profile (dB over median, %.3f ms/bin from 2 ms before peak):'%(1e3/fs))
    print('   '+' '.join('%4.1f'%v for v in 10*np.log10(prof/np.median(f))))
