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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/home/bob")
import pn511_core as P
from radiolock import radio as _radio
from rtldirect import Rtl, serial_of, _lib

RATE = 2.4e6
def index_of(serial):
    for i in range(_lib.rtlsdr_get_device_count()):
        if serial_of(i) == serial: return i
    raise SystemExit(f"dongle {serial!r} not found")

def pilot_freq(x, rate, want_bb, pad=8):
    """Pilot frequency by zero-padded FFT + parabolic interpolation on log-magnitude.

    Parabolic interpolation on a 3-point raw peak is badly biased on a sharp peak, so the
    neighbourhood is zero-padded first -- the same correction the arrival-time estimator needed.
    """
    n = 1 << int(np.floor(np.log2(x.size)))
    w = np.hanning(n); X = np.fft.fft(x[:n]*w); f = np.fft.fftfreq(n, 1.0/rate)
    k0 = int(round(want_bb/(rate/n))) % n
    hw = max(int(20e3/(rate/n)), 8)
    idx = (np.arange(k0-hw, k0+hw+1)) % n
    seg = np.abs(X[idx])
    kp = int(np.argmax(seg))
    # zero-padded refinement around the peak
    m = 64
    lo = max(kp-m, 0); hi = min(kp+m+1, seg.size)
    sub = X[idx[lo:hi]]
    Z = np.fft.fftshift(np.fft.fft(np.fft.ifft(np.fft.ifftshift(sub)), sub.size*pad))
    kz = int(np.argmax(np.abs(Z)))
    y0, y1, y2 = (np.log(np.abs(Z[max(kz-1,0)])+1e-30), np.log(np.abs(Z[kz])+1e-30),
                  np.log(np.abs(Z[min(kz+1, Z.size-1)])+1e-30))
    den = y0-2*y1+y2
    frac = 0.5*(y0-y2)/den if den != 0 else 0.0
    bin_hz = rate/n
    centre = (lo+hi-1)/2.0
    off = ((kz+frac)/pad - (sub.size-1)/2.0) + centre - kp
    return f[idx[kp]] + off*bin_hz, float(np.abs(X[idx[kp]]))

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
