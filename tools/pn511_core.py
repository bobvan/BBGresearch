#!/usr/bin/env python3
"""ATSC 8-VSB Field Sync (PN511) correlation — the receiver-agnostic core.

Lifted from the X310 scripts that produced `docs/measurements/2026-09-13-pn511-atsc-rung.md`
and `2026-09-13-two-dongle-subbands.md`, which lived on one host and nowhere else.  Landing it
here so the next agent inherits a verified correlator instead of writing a new one: this rung
has already been lost once to a retyped sequence and once to a brick-wall mask.

Two rules are built in rather than left to the caller:

  THE SEQUENCE IS GENERATED, NEVER RETYPED.  `pn511_lit.txt` holds the literal from ATSC A/53
  Part 2:2011 §5.3.2.1, and it is checked three ways on every load — length 511, agreement
  with a Galois LFSR (X⁹+X⁷+X⁶+X⁴+X³+X+1, preload 010000000), and the m-sequence property
  (periodic autocorrelation peak 511, every one of the 510 sidelobes exactly −1).  Two
  transcription errors were caught by those assertions; a wrong PN511 correlates to noise and
  is indistinguishable from an absent signal.

  EVERY SPECTRAL MASK IS TUKEY-TAPERED.  A brick wall costs ~9 dB of peak height and
  destabilises peak position — it manufactured a "bandwidth cliff" that had to be retracted.
"""
import os, numpy as np

RS      = 4.5e6*684/286          # 8-VSB symbol rate, 10.762238 MHz
ALPHA   = 0.1152                 # RRC excess bandwidth
FIELD_T = 313*832/RS             # field period, 24.1972 ms
PILOT_OFFSET = 309440.559        # pilot above the channel's lower edge
LIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pn511_lit.txt")

def channel_edge(n):
    if 7 <= n <= 13:  return (174 + (n-7)*6)*1e6
    if 14 <= n <= 36: return (470 + (n-14)*6)*1e6
    raise ValueError(f"channel {n} not supported")

def pn511_symbols(scramble=False, seed=0):
    """The 511 Field Sync symbols as +-5, verified three ways.  Never retype this sequence."""
    b = np.array([int(c) for c in open(LIT).read().strip()])
    assert b.size == 511, f"literal is {b.size} bits, not 511"
    reg = [0,1,0,0,0,0,0,0,0]; taps = {0,2,3,5,6,8}; out = []
    for _ in range(511):
        o = reg[-1]; out.append(o)
        new = [0]*9
        for i in range(8,0,-1): new[i] = reg[i-1] ^ (o if (9-i) in taps else 0)
        new[0] = o; reg = new
    assert out == list(b), "LFSR disagrees with the spec literal"
    s = np.where(b == 1, 1.0, -1.0)
    ac = np.array([np.dot(s, np.roll(s, k)) for k in range(1, 511)])
    assert np.allclose(ac, -1.0), "not an m-sequence: sidelobes are not all -1"
    s = s*5.0
    if scramble:                                   # the control: same power, no structure
        s = s[np.random.default_rng(seed).permutation(s.size)]
    return s

def tukey_mask(f, lo, hi, roll=0.25e6):
    """Tapered band mask.  A brick wall here is a bug, not a simplification."""
    m = np.zeros(f.shape)
    m[(f >= lo+roll) & (f <= hi-roll)] = 1.0
    a = (f > lo) & (f < lo+roll);  m[a] = 0.5*(1-np.cos(np.pi*(f[a]-lo)/roll))
    b = (f > hi-roll) & (f < hi);  m[b] = 0.5*(1-np.cos(np.pi*(hi-f[b])/roll))
    return m

def reference(R, LO, pilot, bands, over=4, N=1<<15, scramble=False, seed=0):
    """Matched filter for the Field Sync, at sample rate R and receiver LO.

    `bands` are PILOT-RELATIVE (lo, hi) pairs in Hz, so a dongle window running from 0.3 MHz
    below the pilot to 2.1 MHz above it is [(-0.3e6, 2.1e6)].

    Built on an oversampled grid and decimated, because a band that reaches beyond +-R/2 of the
    pilot would otherwise be aliased into the mask — which silently removes real signal from
    the reference while leaving it in the capture.
    """
    Rh = R*over
    f = np.fft.fftfreq(N, 1.0/Rh)                       # pilot-relative
    sym = pn511_symbols(scramble=scramble, seed=seed)
    A = np.exp(-2j*np.pi*np.outer(f, np.arange(sym.size)/RS + 8.0/RS)) @ sym
    fa = np.abs(f); f1 = (1-ALPHA)*RS/2; f2 = (1+ALPHA)*RS/2
    H = np.zeros(N); H[fa <= f1] = 1.0
    mm = (fa > f1) & (fa <= f2)
    H[mm] = np.sqrt(0.5*(1+np.cos(np.pi/(ALPHA*RS)*(fa[mm]-f1))))
    X = A*H
    X[f < 0] = 0.0; X[f > 0] *= 2.0                     # 8-VSB keeps the upper sideband
    M = np.zeros(N)
    for lo, hi in bands: M += tukey_mask(f, lo, hi)
    X *= np.clip(M, 0, 1)
    r = np.fft.ifft(X)*np.exp(2j*np.pi*(pilot-LO)*np.arange(N)/Rh)   # to receiver baseband
    Y = np.fft.fft(r); fb = np.fft.fftfreq(N, 1.0/Rh)
    Y[np.abs(fb) > R/2*0.98] = 0.0                      # anti-alias before decimating
    r = np.fft.ifft(Y)[::over]
    return r[:int(1.4*511*R/RS)]

def correlate(x, ref):
    n = 1 << int(np.ceil(np.log2(x.size + ref.size)))
    return np.fft.ifft(np.fft.fft(x, n)*np.conj(np.fft.fft(ref, n)))[:x.size]

def score(c, R, thresh=8.0):
    """Walk the field period out from the global maximum; report sigma, count and jitter.

    Peak HEIGHT is trustworthy and peak POSITION is not, so the jitter uses a rejecting line
    fit and a MAD-based scatter rather than an rms over everything.
    """
    mag = np.abs(c); med = np.median(mag); mad = np.median(np.abs(mag-med))*1.4826
    step = FIELD_T*R; k0 = int(np.argmax(mag))
    idx=[]; fi=[]; sn=[]
    j = -int(k0//step)
    while True:
        c0 = k0 + j*step
        if c0 < 2: j += 1; continue
        if c0 > mag.size-3: break
        lo, hi = max(int(c0-0.25*step),1), min(int(c0+0.25*step), mag.size-2)
        kk = lo + int(np.argmax(mag[lo:hi]))
        idx.append(kk); sn.append((mag[kk]-med)/(mad+1e-12)); fi.append(j); j += 1
    idx=np.array(idx,float); fi=np.array(fi,float); sn=np.array(sn)
    best = float(sn.max()) if sn.size else 0.0
    g = sn > thresh
    if g.sum() < 6:
        return dict(best=best, median=float(np.median(sn)) if sn.size else 0.0,
                    n_over=int(g.sum()), n_slots=int(sn.size), jitter_ns=float("nan"))
    co = np.polyfit(fi[g], idx[g], 1)
    for _ in range(4):
        r = idx[g]-np.polyval(co, fi[g])
        s = np.median(np.abs(r-np.median(r)))*1.4826+1e-9
        keep = np.abs(r-np.median(r)) < 3*s
        if keep.sum() < 6: break
        co = np.polyfit(fi[g][keep], idx[g][keep], 1)
    res = (idx[g]-np.polyval(co, fi[g]))/R*1e9
    return dict(best=best, median=float(np.median(sn[g])), n_over=int(g.sum()),
                n_slots=int(sn.size),
                jitter_ns=float(np.median(np.abs(res-np.median(res)))*1.4826),
                field_period_s=float(co[0]/R))

def deficit_db(pilot_snr_db, pilot_minus_payload_db, bin_hz):
    """How far the payload sits under where a noise-free channel would put it.

    The pilot is ~6.9% of total 8-VSB power, so with FFT bin width `bin_hz` a clean channel
    must show the pilot standing (0.069/0.931)*(5.38e6/bin_hz) above the payload PSD.  Measure
    a smaller gap and what you are calling payload is your own noise floor.  This number
    predicts PN511 detection where pilot SNR does not.
    """
    predicted = 10*np.log10((0.069/0.931)*(5.38e6/bin_hz))
    return pilot_minus_payload_db - predicted, predicted
