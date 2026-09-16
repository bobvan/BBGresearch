#!/usr/bin/env python3
"""One dongle on one ATSC channel, all night: stability and availability.

Two things a survey needs and usually omits, logged per block for hours:

  STABILITY   the pilot's frequency, for ADEV and TDEV.  Uncalibrated -- the comb is NOT
              visible on this receiver at UHF at any gain (measured: discriminant -0.1 dB at
              20, 30 and 40 dB), so the dongle's own TCXO is in every number here and cannot
              be removed.  That is itself the cheap-node result: the payload is receivable
              where the calibration is not.
  AVAILABILITY  PN511 field syncs recovered per block.  "Usable a quarter of the time in
              third-of-a-second stretches" is a far more actionable statement than a level,
              and it is the axis occupancy surveys leave out.

Every block records saturation and the librtlsdr loss verdict so bad blocks can be excluded
afterwards rather than quietly averaged in.  The log is flushed per block and a stop file ends
the run, so killing this is always safe.

Usage: atsc_long.py <chan> <hours> [--secs S] [--period P] [--gain G] [--serial S]
"""
import sys, os, time, argparse, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/home/bob")
import pn511_core as P
from radiolock import radio as _radio
from rtldirect import Rtl, serial_of, _lib
from pair_long import pilot_freq, RATE

def index_of(serial):
    for i in range(_lib.rtlsdr_get_device_count()):
        if serial_of(i) == serial: return i
    raise SystemExit(f"dongle {serial!r} not found")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("chan", type=int); ap.add_argument("hours", type=float)
    ap.add_argument("--secs", type=float, default=2.0)
    ap.add_argument("--period", type=float, default=10.0)
    ap.add_argument("--gain", type=float, default=30.0)
    ap.add_argument("--serial", default="BBG0")
    ap.add_argument("--out", default="/home/bob/atsc_long.csv")
    ap.add_argument("--stop", default="/home/bob/STOP_ATSC")
    A = ap.parse_args()

    low = P.channel_edge(A.chan); pilot = low + P.PILOT_OFFSET
    tune = pilot + 0.9e6
    idx = index_of(A.serial)
    ref_lo = tune
    deadline = time.time() + A.hours*3600
    print(f"ch{A.chan} pilot {pilot/1e6:.6f} MHz on {A.serial}, {A.secs}s every {A.period}s "
          f"for {A.hours} h -> {A.out}", flush=True)

    with _radio("bbgresearch-survey-11", f"overnight ch{A.chan} on {A.serial}",
                resource=f"rtl={A.serial}"):
        new = not os.path.exists(A.out)
        fh = open(A.out, "a")
        if new:
            fh.write("# t_unix,blk,pilot_hz,f_meas_hz,amp,sigma_best,sigma_med,n_over,"
                     "n_slots,jitter_ns,field_ppm,sat,clean\n")
        blk = 0; nbad = 0
        ref = None
        while time.time() < deadline and not os.path.exists(A.stop):
            t0 = time.time()
            try:
                RX = Rtl(index=idx, rate=RATE, freq=tune, direct=0, gain=A.gain)
                x, rep = RX.capture(int(RATE*A.secs)); lo = RX.freq; RX.close()
                sat = float(np.mean((np.abs(x.real) > 0.98) | (np.abs(x.imag) > 0.98)))
                fbb, amp = pilot_freq(x, RATE, pilot-lo)
                fm = lo + fbb
                if ref is None or abs(lo-ref_lo) > 1.0:
                    ref_lo = lo
                    ref = P.reference(RATE, lo, fm, [(-0.3e6, 2.1e6)])
                s = P.score(P.correlate(x, ref), RATE)
                del x
                fppm = ((s.get("field_period_s", float("nan"))-P.FIELD_T)/P.FIELD_T*1e6
                        if s.get("field_period_s") else float("nan"))
                fh.write(f"{t0:.3f},{blk},{pilot:.4f},{fm:.4f},{amp:.1f},"
                         f"{s['best']:.2f},{s['median']:.2f},{s['n_over']},{s['n_slots']},"
                         f"{s.get('jitter_ns',float('nan')):.2f},{fppm:.4f},"
                         f"{sat:.5f},{1 if rep.get('clean') else 0}\n")
            except Exception as ex:
                nbad += 1
                fh.write(f"{t0:.3f},{blk},{pilot:.4f},nan,nan,nan,nan,0,0,nan,nan,nan,0\n")
                print(f"  blk {blk} FAILED: {ex}", flush=True)
            fh.flush()
            if blk % 60 == 0:
                print(f"  blk {blk} {time.strftime('%H:%M:%S')} "
                      f"({nbad} failed so far)", flush=True)
            blk += 1
            dt = A.period - (time.time()-t0)
            if dt > 0: time.sleep(dt)
        fh.close()
        print(f"finished: {blk} blocks, {nbad} failed", flush=True)
