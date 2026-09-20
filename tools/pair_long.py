#!/usr/bin/env python3
"""Two dongles, one transmitter, all night: the floor of two-node time transfer.

BBG deploys pairs of cheap receivers, not USRPs.  Both dongles watch the SAME ATSC pilot, so
the transmitter and the propagation path are common-mode and cancel in the difference -- what
is left is what a base/rover pair of $25 receivers can actually hold.

WHY FREQUENCY AND NOT PHASE.  The two dongles are free-running and their captures start
milliseconds apart.  A millisecond of misalignment is half a million cycles at 518 MHz, so a
phase difference between them is meaningless without a shared epoch.  Each dongle's measured
pilot FREQUENCY, though, is f_true*(1+e_i) regardless of when its block started, so the
fractional difference (e_A - e_B) needs no alignment at all.  Phase is recovered afterwards by
integrating, which is what ADEV and TDEV want anyway.

Robustness, because this runs unattended for hours:
  * every block is wrapped -- a failed capture is logged and the run continues;
  * the log is flushed per block, so killing this is always safe;
  * a stop file ends it cleanly;
  * per-block saturation and the librtlsdr loss verdict are recorded, so a bad block can be
    excluded afterwards instead of quietly averaging in.

Usage: pair_long.py <chan> <hours> [--secs S] [--period P] [--gain G] [--out FILE]
"""
import sys, os, time, argparse, threading, numpy as np
# Own directory FIRST. Inserting /home/bob last makes it win, and it holds stale copies
# (an rtldirect.py that wedges the dongle above ~2^19 samples, a combcompress.py with no
# fit_grid). It also silently re-orders sys.path for whatever imported THIS module.
sys.path.insert(0, "/home/bob")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pn511_core as P
from radiolock import radio as _radio
from rtldirect import Rtl, serial_of, _lib

RATE = 2.4e6
def index_of(serial):
    for i in range(_lib.rtlsdr_get_device_count()):
        if serial_of(i) == serial: return i
    raise SystemExit(f"dongle {serial!r} not found")

def pilot_freq(x, rate, want_bb, pad=8):
    """Pilot frequency: Hanning FFT, peak search near the prediction, parabolic refinement.

    ⚠ CORRECTED 2026-09-20.  The previous version refined the peak by re-transforming a slice
    of the spectrum and mapping the zero-padded index back by hand.  That arithmetic carried a
    CONSTANT +0.5 bin offset -- verified against tones placed at exact bin centres, where it
    returned bin + 0.5000 bin at every frequency and every fractional position.  A fixed offset
    is invisible in any stability statistic, which is why six hours of ADEV never showed it; it
    only appears against a known truth.  Found by measuring the interpolator's bias floor
    instead of assuming it.

    Parabolic interpolation on log-magnitude of a Hanning-windowed peak is used instead: simple
    enough to verify, and measured at <=0.018 Hz worst case over a bin at 40 dB SNR, against a
    half-bin error of 0.572 Hz in the version it replaces.  The residual is scalloping and is
    ~0.016 bin, so it scales with 1/T and sets the short-fragment floor.
    """
    n = 1 << int(np.floor(np.log2(x.size)))
    w = np.hanning(n); X = np.abs(np.fft.fft(x[:n]*w)); f = np.fft.fftfreq(n, 1.0/rate)
    bin_hz = rate/n
    k0 = int(round(want_bb/bin_hz)) % n
    hw = max(int(20e3/bin_hz), 8)
    idx = (np.arange(k0-hw, k0+hw+1)) % n
    kp = int(idx[int(np.argmax(X[idx]))])
    y0 = np.log(X[(kp-1) % n] + 1e-30)
    y1 = np.log(X[kp] + 1e-30)
    y2 = np.log(X[(kp+1) % n] + 1e-30)
    den = y0 - 2*y1 + y2
    d = 0.5*(y0-y2)/den if den != 0 else 0.0
    if not np.isfinite(d) or abs(d) > 1.0: d = 0.0
    return float(f[kp] + d*bin_hz), float(X[kp])

def grab(serial, idx, secs, gain, freq, out):
    try:
        RX = Rtl(index=idx, rate=RATE, freq=freq, direct=0, gain=gain)
        x, rep = RX.capture(int(RATE*secs)); lo = RX.freq; RX.close()
        out[serial] = (x, rep, lo, time.time())
    except Exception as ex:
        out[serial] = (None, {"clean": False, "err": str(ex)}, None, time.time())

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("chan", type=int); ap.add_argument("hours", type=float)
    ap.add_argument("--secs", type=float, default=1.0)
    ap.add_argument("--period", type=float, default=4.0)
    ap.add_argument("--gain", type=float, default=30.0)
    ap.add_argument("--out", default="/home/bob/pair_long.csv")
    ap.add_argument("--stop", default="/home/bob/STOP_PAIR")
    A = ap.parse_args()

    low = P.channel_edge(A.chan); pilot = low + P.PILOT_OFFSET
    tune = pilot + 0.9e6                       # pilot at -0.9 MHz, off the DC spike
    ia, ib = index_of("BBG0"), index_of("BBG1")
    deadline = time.time() + A.hours*3600
    print(f"ch{A.chan} pilot {pilot/1e6:.6f} MHz, tune {tune/1e6:.4f}, "
          f"{A.secs}s every {A.period}s for {A.hours} h", flush=True)

    with _radio("bbgresearch-survey-11", f"overnight pair run ch{A.chan}", resource="rtl=BBG0"), \
         _radio("bbgresearch-survey-11", f"overnight pair run ch{A.chan}", resource="rtl=BBG1"):
        new = not os.path.exists(A.out)
        fh = open(A.out, "a")
        if new:
            fh.write("# t_unix,blk,fA_hz,ampA,satA,cleanA,fB_hz,ampB,satB,cleanB,pilot_hz\n")
        blk = 0
        while time.time() < deadline and not os.path.exists(A.stop):
            t_blk = time.time()
            res = {}
            ta = threading.Thread(target=grab, args=("BBG0", ia, A.secs, A.gain, tune, res))
            tb = threading.Thread(target=grab, args=("BBG1", ib, A.secs, A.gain, tune, res))
            ta.start(); tb.start(); ta.join(); tb.join()
            row = [f"{t_blk:.3f}", str(blk)]
            ok = True
            for s in ("BBG0", "BBG1"):
                x, rep, lo, _ = res.get(s, (None, {"clean": False}, None, 0))
                if x is None:
                    row += ["nan", "nan", "nan", "0"]; ok = False; continue
                sat = float(np.mean((np.abs(x.real) > 0.98) | (np.abs(x.imag) > 0.98)))
                try:
                    fbb, amp = pilot_freq(x, RATE, pilot-lo)
                    row += [f"{lo+fbb:.4f}", f"{amp:.1f}", f"{sat:.5f}",
                            "1" if rep.get("clean") else "0"]
                except Exception as ex:
                    row += ["nan", "nan", f"{sat:.5f}", "0"]; ok = False
                del x
            row.append(f"{pilot:.4f}")
            fh.write(",".join(row)+"\n"); fh.flush()
            if blk % 50 == 0:
                print(f"  blk {blk} t={time.time()-t_blk+0:.1f}s {'ok' if ok else 'PARTIAL'} "
                      f"{time.strftime('%H:%M:%S')}", flush=True)
            blk += 1
            dt = A.period - (time.time()-t_blk)
            if dt > 0: time.sleep(dt)
        fh.close()
        print(f"finished after {blk} blocks", flush=True)
