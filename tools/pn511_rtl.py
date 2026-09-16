#!/usr/bin/env python3
"""PN511 Field Sync on an RTL-SDR: the cheap-node question.

The correlator is `pn511_core`, lifted unchanged from the X310 work.  What is new here is only
the capture front end -- a dongle at 2.4 MS/s instead of a USRP at 12.5-20 MS/s -- because the
question BBG actually has to answer is what a $25 receiver can do, not what the calibration
instrument can.

Two priors conflict and this measures between them: the original ch22 work concluded PN511
"needs >=4 MHz (no RTL-SDR)", and the two-dongle sub-band measurement RETRACTED that, showing
the apparent cliff was a brick-wall masking artifact and detection survives to 2.0 MHz.  A
single 2.4 MS/s dongle is therefore marginal-but-not-excluded, which is the interesting case.

GEOMETRY.  8-VSB puts its payload in the 5.38 MHz ABOVE the pilot.  The dongle is tuned 0.9 MHz
above the pilot so its 2.4 MHz window runs from 0.3 MHz below the pilot to 2.1 MHz above it --
keeping the pilot inside the window as a frequency reference while spending the rest of the
band on payload.

NOTHING IS CLAIMED ON AIR UNTIL THE SELF-TEST PASSES: a synthesised field sync buried in noise
at a known in-band SNR must be recovered.  If it is not, the reference or the correlator is
wrong and no on-air number means anything.  Two further controls run on every real capture --
a scrambled PN511 (same power, no structure) and a shuffled capture (same spectrum, no time
structure).

Usage:  pn511_rtl.py <serial> [channels...] [--secs S] [--gain G]
"""
import sys, os, time, argparse, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/home/bob")
import pn511_core as P
from radiolock import radio as _radio
from rtldirect import Rtl, serial_of, _lib

RATE = 2.4e6
BAND = (-0.3e6, 2.1e6)          # pilot-relative window the dongle covers
LO_ABOVE_PILOT = 0.9e6          # centres that window

def index_of(serial):
    for i in range(_lib.rtlsdr_get_device_count()):
        if serial_of(i) == serial: return i
    raise SystemExit(f"dongle {serial!r} not found")

def self_test(ref, rate, snrs=(-10, -15, -20, -25, -30), nfields=40, seed=7):
    """Synthesise field syncs in noise and recover them.  The gate on everything below."""
    rng = np.random.default_rng(seed)
    step = P.FIELD_T*rate
    n = int(step*nfields) + ref.size + 10
    clean = np.zeros(n, complex)
    for k in range(nfields):
        i = int(round(k*step)) + 5
        clean[i:i+ref.size] += ref
    sp = np.sqrt((np.abs(clean[clean != 0])**2).mean())
    print("  self-test (synthesised field sync in noise):")
    ok = None; best_by_snr = []
    for snr in snrs:
        nz = sp*10**(-snr/20.0)/np.sqrt(2)      # SNR_dB = 20*log10(sp/nz)
        x = clean + (rng.normal(0, nz, n) + 1j*rng.normal(0, nz, n))
        s = P.score(P.correlate(x, ref), rate)
        flag = "recovered" if s["best"] > 8 else "lost"
        print(f"    in-band SNR {snr:+4d} dB -> best {s['best']:6.1f} sigma, "
              f"{s['n_over']:3d}/{s['n_slots']} slots over 8 sigma   [{flag}]")
        if s["best"] > 8: ok = snr
        best_by_snr.append((snr, s["best"]))
    # DIRECTION CHECK: sigma must FALL as SNR falls.  The first version of this test had the
    # noise scaling inverted, so it silently exercised +10..+30 dB and passed trivially --
    # a control that cannot fail is not a control.
    # Compare the ends, not every step: once the signal is lost, sigma is just noise and
    # wiggles.  An inverted scaling shows up unmistakably as the trend running the wrong way.
    order_ok = (len(best_by_snr) < 2) or (best_by_snr[0][1] > best_by_snr[-1][1] + 3.0)
    if not order_ok:
        print("    => SELF-TEST INVALID: sigma does not fall as SNR falls, so the noise")
        print("       scaling is wrong and this test is not exercising what it claims\n")
        return False
    print(f"    => correlator recovers down to {ok:+d} dB in-band SNR, monotone in SNR\n"
          if ok is not None else
          "    => SELF-TEST FAILED -- nothing below is meaningful\n")
    return ok is not None

def spectrum(x, rate, nfft=1<<21):
    n = min(nfft, x.size); w = np.hanning(n)
    X = np.fft.fftshift(np.fft.fft(x[:n]*w))
    return 10*np.log10(np.abs(X)**2 + 1e-30), np.fft.fftshift(np.fft.fftfreq(n, 1.0/rate)), rate/n

def measure_channel(idx, ch, secs, gain):
    low = P.channel_edge(ch); pilot = low + P.PILOT_OFFSET
    RX = Rtl(index=idx, rate=RATE, freq=pilot+LO_ABOVE_PILOT, direct=0, gain=gain)
    x, rep = RX.capture(int(RATE*secs)); lo = RX.freq; RX.close()
    sat = float(np.mean((np.abs(x.real) > 0.98) | (np.abs(x.imag) > 0.98)))

    db, f, binhz = spectrum(x, RATE)
    k0 = int(round((pilot-lo - f[0])/(f[1]-f[0]))); hw = int(8e3/(f[1]-f[0]))
    seg = db[k0-hw:k0+hw+1]; kp = k0-hw+int(np.argmax(seg))
    a, b = int(60e3/(f[1]-f[0])), int(300e3/(f[1]-f[0]))
    noise = np.median(np.concatenate([db[kp-b:kp-a], db[kp+a:kp+b]]))
    pilot_snr = db[kp]-noise
    pilot_meas = lo + f[kp]
    # payload PSD: median over 0.6-1.9 MHz above the pilot, well inside the window
    m = (f > (pilot-lo)+0.6e6) & (f < (pilot-lo)+1.9e6)
    payload = float(np.median(db[m]))
    gap = db[kp]-payload
    deficit, predicted = P.deficit_db(pilot_snr, gap, binhz)

    ref = P.reference(RATE, lo, pilot_meas, [BAND])
    s = P.score(P.correlate(x, ref), RATE)
    sc = P.score(P.correlate(x, P.reference(RATE, lo, pilot_meas, [BAND], scramble=True)), RATE)
    xs = x.copy(); np.random.default_rng(1).shuffle(xs)
    sh = P.score(P.correlate(xs, ref), RATE)
    del x, xs
    return dict(ch=ch, pilot_snr=pilot_snr, pilot_off=pilot_meas-pilot, gap=gap,
                deficit=deficit, predicted=predicted, binhz=binhz, sat=sat,
                clean=rep.get("clean"), sync=s, scram=sc, shuf=sh, lo=lo)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("serial"); ap.add_argument("channels", nargs="*", type=int, default=[22])
    ap.add_argument("--secs", type=float, default=2.0)
    ap.add_argument("--gain", type=float, default=30.0)
    ap.add_argument("--no-selftest", action="store_true")
    A = ap.parse_args()
    idx = index_of(A.serial)
    print(f"PN511 on {A.serial} (index {idx}), {RATE/1e6:.1f} MS/s, gain {A.gain} dB, "
          f"{A.secs} s/channel")
    print(f"window {BAND[0]/1e6:+.1f} to {BAND[1]/1e6:+.1f} MHz about the pilot, "
          f"Tukey-tapered; field period {P.FIELD_T*1e3:.4f} ms\n")

    ref0 = P.reference(RATE, P.channel_edge(22)+P.PILOT_OFFSET+LO_ABOVE_PILOT,
                       P.channel_edge(22)+P.PILOT_OFFSET, [BAND])
    if not A.no_selftest and not self_test(ref0, RATE):
        sys.exit("self-test failed")

    with _radio("bbgresearch-survey-11", f"PN511 survey on {A.serial}",
                resource=f"rtl={A.serial}"):
        rows = []
        for ch in A.channels:
            r = measure_channel(idx, ch, A.secs, A.gain)
            rows.append(r)
            s, sc, sh = r["sync"], r["scram"], r["shuf"]
            print(f"  ch{ch:<3d} pilot {r['pilot_snr']:5.1f} dB ({r['pilot_off']:+7.1f} Hz)  "
                  f"pilot-payload {r['gap']:5.1f} dB  predicted {r['predicted']:5.1f}  "
                  f"DEFICIT {r['deficit']:+6.1f} dB")
            print(f"        PN511 best {s['best']:6.1f} sigma, median {s['median']:6.1f}, "
                  f"{s['n_over']:3d}/{s['n_slots']} fields over 8 sigma"
                  f"{'   <== DETECTED' if s['n_over'] >= 6 else ''}")
            print(f"        controls: scrambled {sc['best']:5.1f} sigma, "
                  f"shuffled {sh['best']:5.1f} sigma   "
                  f"[{'clean' if max(sc['best'], sh['best']) < s['best']*0.6 else 'CONTROLS TOO HIGH'}]")
            if s["n_over"] >= 6:
                print(f"        arrival jitter {s['jitter_ns']:.1f} ns (MAD), "
                      f"field period {s['field_period_s']*1e3:.6f} ms "
                      f"({(s['field_period_s']-P.FIELD_T)/P.FIELD_T*1e6:+.2f} ppm)")
            print(f"        saturation {100*r['sat']:.3f}%, capture clean={r['clean']}\n")
        print("=== summary: does the deficit predict detection? ===")
        print(f"  {'ch':>4} {'pilot dB':>9} {'deficit dB':>11} {'PN511 sigma':>12} {'fields':>8}")
        for r in sorted(rows, key=lambda r: -r["deficit"]):
            print(f"  {r['ch']:>4} {r['pilot_snr']:>9.1f} {r['deficit']:>11.1f} "
                  f"{r['sync']['best']:>12.1f} {r['sync']['n_over']:>4}/{r['sync']['n_slots']}")
