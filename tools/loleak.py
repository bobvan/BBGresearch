#!/usr/bin/env python3
"""loleak -- does a NEIGHBOUR dongle's tuner LO leak into this dongle through a shared feed?  (Caleb + Survey, 2026-10-21)

An R820T in tuner mode runs its LO at f_tune + IF (librtlsdr's r82xx: IF = 3.57 MHz, high side) and leaks some of it out of its
antenna port.  When two receivers share an active splitter (TimeHat's CM-3424: out 1 = BBG1, a spare out = MadHat's feed, NANO1
behind it), a neighbour's LO can reach the victim as a CW line at a frequency that HOPS with the neighbour's schedule.

The test is a TIME-GATED line: capture the victim continuously across many neighbour dwells, tuned so the predicted LO sits
--offset Hz from DC, and track the strongest bin within +-search Hz of the prediction in short slices.  A leak is a line that is
present IN the neighbour's dwell at that tune and absent outside it.  The dwell times are NOT read here (the neighbour is another
host's radio, never touched): reduce against the neighbour's capture sidecars (t_start, fc_hz) afterwards.

Raw retained: the victim's IQ mixed down to the prediction and decimated to ~16 kHz (complex64), the whole capture, so any later
question about the line can be answered without re-capturing.  Plus the per-slice table.

  loleak.py --serial BBG1 --neighbour-fc 500.8094406e6 [--if 3.57e6] [--offset -500e3] [--secs 32] [--gain 0] --out DIR
  loleak.py --selftest
"""
import argparse, json, os, sys, time

# ---- CLI FIRST: --help must not touch hardware. ----
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--serial", default="BBG1")
ap.add_argument("--neighbour-fc", type=float, help="the neighbour's commanded tune, Hz")
ap.add_argument("--if", dest="if_hz", type=float, default=3.57e6, help="neighbour tuner IF, Hz (LO = fc + IF)")
ap.add_argument("--offset", type=float, default=-500e3, help="where the predicted LO sits in the victim's baseband, Hz")
ap.add_argument("--secs", type=float, default=32.0)
ap.add_argument("--rate", type=float, default=2.048e6)
ap.add_argument("--gain", type=float, default=0.0)
ap.add_argument("--slice", type=float, default=0.25, help="slice length, s")
ap.add_argument("--search", type=float, default=3000.0, help="+- Hz around the prediction")
ap.add_argument("--input", default="", help="one line describing the victim's feed (recorded)")
ap.add_argument("--out", default=os.path.expanduser("~/loleak"))
ap.add_argument("--selftest", action="store_true", help="synthetic gated line; no hardware")
args = ap.parse_args()
if args.neighbour_fc is not None and args.neighbour_fc < 1e5:
    sys.exit("loleak: --neighbour-fc is in Hz (e.g. 500.8094406e6)")

import numpy as np


def slices(x, fs, f_pred_bb, search, sl):
    """Per slice: (peak Hz relative to the prediction, peak dB over the window median, the window median in dBFS per bin).
    The median is RECORDED because a dwell inside a fade lowers it and inflates 'dB over median' (Survey, 2026-10-21)."""
    n = int(round(sl * fs)); out = []
    w = np.hanning(n).astype(np.float32)
    fr = np.fft.fftfreq(n, 1 / fs)
    k = np.abs(fr - f_pred_bb) <= search
    for i in range(x.size // n):
        P = np.abs(np.fft.fft(x[i * n:(i + 1) * n] * w)) ** 2
        Pk = P[k]; j = int(np.argmax(Pk))
        med = np.median(Pk)
        out.append((float(fr[k][j] - f_pred_bb), float(10 * np.log10(Pk[j] / med)), float(10 * np.log10(med / (n / 2) ** 2 + 1e-30))))
    return out


def narrowband(x, fs, f_bb, dec=128):
    """Mix f_bb to DC and boxcar-decimate by dec (fs/dec ~ 16 kHz at 2.048 MS/s): the retained raw."""
    t = np.arange(x.size, dtype=np.float64)
    cyc = (f_bb / fs) * t; cyc -= np.floor(cyc)
    y = x * np.exp(-2j * np.pi * cyc).astype(np.complex64)
    m = y.size // dec * dec
    return y[:m].reshape(-1, dec).mean(1).astype(np.complex64)


def _selftest():
    rng = np.random.default_rng(3); fs = 2.048e6; sl = 0.25; L = int(8 * fs)
    x = ((rng.normal(size=L) + 1j * rng.normal(size=L)) * 0.05).astype(np.complex64)
    f_bb = -500e3 + 417.0; t = np.arange(L) / fs
    on = (t % 4.0) < 2.0                                            # the neighbour dwells 2 s of every 4
    x += (on * 0.002 * np.exp(2j * np.pi * f_bb * t)).astype(np.complex64)
    r = slices(x, fs, -500e3, 3000.0, sl)
    db = np.array([v[1] for v in r]); assert all(np.isfinite(v[2]) for v in r); gate = np.array([((i * sl + sl / 2) % 4.0) < 2.0 for i in range(len(r))])
    assert db[gate].min() > db[~gate].max() + 6, (db[gate], db[~gate])          # the GATED line separates
    assert all(abs(v[0] - 417.0) < 5 for v, g in zip(r, gate) if g), r          # and sits where it was put
    nb = narrowband(x, fs, -500e3); assert nb.size == L // 128
    print(f"selftest OK -- gated line: in-dwell min {db[gate].min():.1f} dB, out-of-dwell max {db[~gate].max():.1f} dB; "
          f"offset recovered within 5 Hz; narrowband raw {nb.size} samples")


if args.selftest:
    _selftest(); sys.exit(0)
if args.neighbour_fc is None:
    sys.exit("loleak: --neighbour-fc required")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from radiolock import radio
from rtldirect import Rtl

f_lo = args.neighbour_fc + args.if_hz
fc = f_lo - args.offset                                             # victim tune: the LO lands at baseband +offset
nsamp = int(args.secs * args.rate)
os.makedirs(args.out, exist_ok=True)
stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
base = os.path.join(args.out, f"loleak-{args.serial}-{int(round(args.neighbour_fc))}-{stamp}")
with radio("caleb-loleak", f"LO-leak watch for a neighbour at {args.neighbour_fc:.0f} Hz", device=f"rtl-{args.serial}"):
    rx = Rtl(rate=args.rate, freq=fc, gain=args.gain, serial=args.serial)
    try:
        fc_rb = float(rx.freq); xtal = getattr(rx, "xtal_hz", None); cond = getattr(rx, "conditions", {})
        t_call = time.time()
        x, rep = rx.capture(nsamp)
        t_ret = time.time()
    finally:
        rx.close()
if x is None:
    sys.exit(f"loleak: short capture {rep}")
f_bb = f_lo - fc_rb
adc_peak = float(np.max(np.abs(x))); clip_frac = float(np.mean((np.abs(x.real) > 0.99) | (np.abs(x.imag) > 0.99)))   # the headroom, PERSISTED
r = slices(x, args.rate, f_bb, args.search, args.slice)
t0_est = t_ret - nsamp / args.rate                                  # first-sample host time, estimated from the return
np.save(base + "-nb.npy", narrowband(x, args.rate, f_bb))
meta = dict(tool="loleak.py", serial=args.serial, input=args.input, neighbour_fc_hz=args.neighbour_fc, if_hz=args.if_hz,
            f_lo_pred_hz=f_lo, fc_req_hz=fc, fc_readback_hz=fc_rb, f_pred_baseband_hz=f_bb, gain_db=args.gain, rate=args.rate,
            xtal_hz=xtal, conditions=cond, adc_peak=adc_peak, clip_frac=clip_frac, t_call=t_call, t_return=t_ret, t0_est=t0_est, capture=rep, slice_s=args.slice,
            search_hz=args.search, nb_decimation=128,
            slices=[dict(t=round(t0_est + (i + 0.5) * args.slice, 3), df_hz=round(a, 1), db=round(b, 2), median_dbfs=round(c, 2)) for i, (a, b, c) in enumerate(r)])
json.dump(meta, open(base + ".json", "w"), indent=1)
db = np.array([b for _, b, _ in r])
print(f"{base}.json  clean={rep['clean']}  adc_peak {adc_peak:.3f}  clip {clip_frac:.2e}  slices {len(r)}  peak dB over window median: median {np.median(db):.1f}, "
      f"p90 {np.percentile(db, 90):.1f}, max {db.max():.1f}")
