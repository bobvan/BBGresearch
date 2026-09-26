#!/usr/bin/env python3
"""Per-band linear envelope for the RSPduo: the IFGR that puts ADC peak on target,
measured at the capture length the real run will use.

WHY THIS IS STEP ONE AND NOT A PARALLEL TASK.  A frequency-response or group-delay
sweep taken at ONE gain across several bands measures COMPRESSION, not response.
MEASURED by Survey 2026-09-24: at a single IFGR 52 across eight HF bands, ADC peak
ran 0.15 to 0.65 -- three bands past the 0.4 guidance of
`rspduo-compression-and-bands`, four wasting most of the converter.  There is ONE
internal compression limit spanning bands, so a hot low band costs headroom
everywhere.  And on 2026-09-22 an entire RSPduo campaign ran at ADC peak 1.04 with
6.33% of samples over 0.4; correcting the gain moved the comb grid 16.47 -> 38.73 dB
and the gate pass rate 3% -> 99%.

THREE MEASURED TRAPS THIS TOOL IS BUILT AROUND, all Survey's, 2026-09-24:

  1. THE RATE REQUEST IS SILENTLY PROMOTED.  100 kS/s and 200 kS/s both come back as
     2 MS/s; 250 k, 500 k, 1 M, 2 M are honoured.  So the ACTUAL rate is read back
     and recorded, never the request -- same shape as getFrequency() reporting the
     request rather than the achieved LO.

  2. GAIN MUST BE CALIBRATED AT THE CAPTURE LENGTH YOU WILL USE.  ADC peak on a
     0.25 s capture UNDER-READS a 2 s capture by 1.7-2.2x, because a longer record
     catches more peak excursions.  Calibrating short and running long runs hot by
     4-5 dB.  Hence --secs, defaulting to the length of a real block, and it is
     recorded with every row.

  3. NARROWER BANDWIDTH NEEDS MATERIALLY MORE GAIN.  At 10 MHz: 2 MS/s wants
     IFGR 52 for ADC 0.325, 500 kS/s wants 36 for 0.349, 250 kS/s wants 32 for
     0.357.  So an envelope is per (band, rate) and not per band alone.

TARGET 0.30, not 0.40.  0.4 is the documented ceiling; sitting on a ceiling leaves
no margin for the signal environment changing between calibration and use, and HF
broadcast levels move by more than that over an evening.
"""
import argparse, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rspcap
from SoapySDR import SOAPY_SDR_RX
from radiolock import radio

TARGET_PEAK = 0.30
CEILING = 0.40          # rspduo-compression-and-bands


def adc_peak(r, nsamp, tries=3):
    """ADC peak and rail fraction, RETRYING a not-clean capture.

    A lossy block's peak is not the peak of a contiguous record, so a dirty capture
    must not be used -- but nor should one dirty capture end the measurement.  The
    RSPduo re-enumerates spontaneously (Survey measured USB dev 058 -> 059 mid-sweep,
    recovering on its own; three more during this tool's first run), so a transient
    is the expected case and a retry is the right response.

    Returns NaN only after `tries` failures, and the caller MUST distinguish that
    from a real out-of-range reading -- see find_ifgr.
    """
    for _ in range(tries):
        x, rep = r.capture(nsamp)
        if x is not None and rep.get("clean"):
            a = np.abs(x)
            return float(a.max()), float(np.mean(a >= 0.999))
        time.sleep(0.5)
    return float("nan"), float("nan")


def find_ifgr(devargs, freq, rate, bw, ant, secs, lo=20.0, hi=59.0, tol=0.5):
    """Bisect IFGR for ADC peak ~= TARGET_PEAK.  Peak falls monotonically with IFGR
    (IFGR is a gain REDUCTION), so bisection is valid; verified by the bracket check."""
    def peak_at(g):
        r = rspcap.Rsp(devargs=devargs, rate=rate, freq=freq, bandwidth=bw,
                       antenna=ant, ifgr=float(g), rfgr=0.0, agc=False)
        try:
            n = int(r.rate * secs)
            pk, rail = adc_peak(r, n)
            return pk, rail, float(r.rate), float(r.dev.getBandwidth(SOAPY_SDR_RX, 0))
        finally:
            del r
    p_lo, _, actual_rate, actual_bw = peak_at(lo)     # most gain  -> highest peak
    p_hi, _, _, _ = peak_at(hi)                       # least gain -> lowest peak
    # A FAILED CAPTURE IS NOT AN UNBRACKETED TARGET.  The first version compared NaN
    # against the target -- always False -- and reported "NO -- edge", so a USB
    # transient came out looking like a band the IFGR range cannot reach.  MEASURED
    # 2026-09-24: 7.85 MHz read "edge at 0.100" purely because its low-IFGR probe was
    # lost to a re-enumeration.  Two unrelated findings under one label.
    if np.isnan(p_lo) or np.isnan(p_hi):
        return (float("nan"), float("nan"), float("nan"),
                actual_rate, actual_bw, "capture_failed")
    if not (p_hi < TARGET_PEAK < p_lo):
        # genuinely out of reach: report the edge AND the direction, never as found
        edge = lo if abs(p_lo - TARGET_PEAK) < abs(p_hi - TARGET_PEAK) else hi
        pk, rail, _, _ = peak_at(edge)
        why = "too_hot_at_min_gain" if p_hi > TARGET_PEAK else "too_cold_at_max_gain"
        return edge, pk, rail, actual_rate, actual_bw, why
    while hi - lo > tol:
        mid = (lo + hi) / 2.0
        p, _, _, _ = peak_at(mid)
        if p > TARGET_PEAK:
            lo = mid
        else:
            hi = mid
    g = hi
    pk, rail, _, _ = peak_at(g)
    return g, pk, rail, actual_rate, actual_bw, "ok"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--devargs", default="driver=sdrplay,mode=ST")
    ap.add_argument("--antenna", default="Tuner 1 50 ohm")
    ap.add_argument("--rate", type=float, default=2.0e6)
    ap.add_argument("--bandwidth", type=float, default=None)
    ap.add_argument("--secs", type=float, default=2.0,
                    help="capture length -- calibrate at the length you will USE")
    ap.add_argument("--freqs", default="2.5e6,5e6,7.85e6,10e6,15e6,20e6")
    ap.add_argument("--out", default=os.path.expanduser("~/rsp-envelope.jsonl"))
    a = ap.parse_args()
    freqs = [float(f) for f in a.freqs.split(",")]

    print(f"  target ADC peak {TARGET_PEAK} (ceiling {CEILING}), "
          f"{a.secs:.2f} s captures, rate requested {a.rate/1e6:.3f} MS/s")
    print(f"  {'tune MHz':>9} {'IFGR':>6} {'ADC pk':>7} {'rail%':>7} "
          f"{'rate MS/s':>10} {'BW kHz':>8}  status")
    with radio("caleb", "RSPduo per-band linear envelope", device="rspduo"), \
         open(a.out, "a") as fh:
        for f in freqs:
            try:
                g, pk, rail, ar, abw, ok = find_ifgr(
                    a.devargs, f, a.rate, a.bandwidth, a.antenna, a.secs)
            except Exception as e:
                print(f"  {f/1e6:9.3f}  failed: {str(e)[:60]}")
                continue
            rec = {"t": time.time(), "tune_hz": f, "ifgr": g, "adc_peak": pk,
                   "rail_frac": rail, "rate_req": a.rate, "rate_actual": ar,
                   "bandwidth_hz": abw, "secs": a.secs, "antenna": a.antenna,
                   "devargs": a.devargs, "target_peak": TARGET_PEAK,
                   "status": ok}
            fh.write(json.dumps(rec, default=float) + "\n"); fh.flush()
            print(f"  {f/1e6:9.3f} {g:6.1f} {pk:7.3f} {100*rail:6.2f}% "
                  f"{ar/1e6:10.3f} {abw/1e3:8.1f}  {ok}")
            if ar != a.rate:
                print(f"      ** rate PROMOTED: asked {a.rate/1e6:.3f}, got "
                      f"{ar/1e6:.3f} MS/s -- recorded as actual")


if __name__ == "__main__":
    main()
