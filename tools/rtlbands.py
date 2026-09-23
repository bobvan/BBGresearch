#!/usr/bin/env python3
r"""The same band scan as rspbands.py, run on an RTL-SDR instead.

WHY: `rspbands.py` measures the WHOLE path -- injector comb, cable, pad,
mismatch, and receiver.  So it cannot say whether a feature belongs to the comb
or to the radio.  Running the identical analysis with a different receiver on the
SAME chain settles it: whatever MOVES is the receiver, whatever stays is the
chain.

The immediate question is the hole at roughly 20-75 MHz, where the RSPduo finds
no comb line structure at all (discriminant -2 to +3 dB across eleven
consecutive points) while returning 22.6 dB at 10 MHz and 24.1 dB at 125 MHz.

EVERYTHING BELOW THE RADIO IS IMPORTED, NOT REIMPLEMENTED.  `level`, the grid
fit, the discriminant gate and the two-gain linearity check all come from
`rspbands`, because a comparison between receivers is only a comparison if the
analysis is byte-identical.

Two differences forced by the hardware, both recorded rather than hidden:
  * The R820T2 tuner starts around 24 MHz, so the bottom of the hole is out of
    reach through the tuner.  Direct sampling could reach it but is a different
    signal path and would not be the same measurement.
  * librtlsdr has no retune-in-place in our wrapper, so each point closes and
    reopens the device.  That is ~0.1 s and it also guarantees a clean state.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combcompress as cc
from radiolock import radio
from rspbands import level, probe          # the identical analysis
from rtldirect import Rtl, serial_of


class RtlAdapter:
    """Give an RTL-SDR the same surface rspbands expects of an RSPduo.

    `set_ifgr` is expressed as a gain REDUCTION from the tuner's maximum step, so
    the sense matches the RSPduo (larger number = less signal) and the linearity
    arithmetic in probe() is shared rather than duplicated.  It returns the
    reduction actually APPLIED after snapping to a real tuner step -- the
    dongle's gain readback is a cached echo of the request, so snapping here is
    what makes the recorded condition true.
    """

    def __init__(self, index, rate, freq, steps, direct=0):
        self.index, self.rate_req = index, float(rate)
        self.direct = int(direct)
        self.steps = sorted(steps)
        self.gmax = self.steps[-1]
        self.freq_req = float(freq)
        self.gain = self.gmax
        self.ifgr = 0.0
        self.dev = None
        self._open()

    def _open(self):
        if self.dev is not None:
            try:
                self.dev.close()
            except Exception:
                pass
        self.dev = Rtl(self.index, rate=self.rate_req, freq=self.freq_req,
                       direct=self.direct, gain=self.gain)
        self.rate = float(self.dev.rate)
        self.freq = float(self.dev.freq)

    def __getattr__(self, name):
        """Fall through to the wrapped `Rtl` for anything this adapter does not define.

        MEASURED 2026-09-23: `_open()` copied `rate` and `freq` ACROSS BY HAND, so when
        `Rtl` grew `xtal_hz` the adapter silently returned nothing for it -- and
        `wwvrun.one()`'s `getattr(r, "xtal_hz", None)` therefore recorded
        `ddc_offset_hz = None` on every block of a validation run whose entire purpose
        was that observable.  Seven minutes of bench lost, and only because the
        refuse-to-guess default made the absence visible; a 28.8 MHz default would have
        recorded a plausible wrong number instead.

        It is a cousin of "computed and then dropped": the value was computed, it was
        reachable, and it was never reached.  **A wrapper that WHITELISTS attributes
        goes stale every time the wrapped class grows one; delegation cannot.**  So this
        forwards rather than adding `xtal_hz` to the list and waiting for the next one.

        `rate` and `freq` stay explicit above because the adapter converts them to float
        and re-reads them on retune; normal lookup finds those first and never gets here.
        """
        # Guard the pre-`_open` window and dunder probing, or this recurses.
        if name.startswith("_"):
            raise AttributeError(name)
        dev = self.__dict__.get("dev")
        if dev is None:
            raise AttributeError(name)
        return getattr(dev, name)

    def set_freq_checked(self, hz, tol_hz=2e3):
        self.freq_req = float(hz)
        self._open()
        if abs(self.freq - float(hz)) > tol_hz:
            raise RuntimeError(f"retune refused: asked {hz/1e6:.6f} MHz, "
                               f"dongle reports {self.freq/1e6:.6f} MHz")
        return self.freq

    def set_ifgr(self, reduction):
        want = self.gmax - float(reduction)
        self.gain = min(self.steps, key=lambda g: abs(g - want))
        self._open()
        self.ifgr = self.gmax - self.gain        # the reduction ACTUALLY applied
        return self.ifgr

    def set_rfgr(self, v):
        return 0.0

    def capture(self, nsamp):
        return self.dev.capture(nsamp)

    def conditions(self):
        return {"radio": "rtl", "serial": serial_of(self.index),
                "direct_sampling": self.direct,
                "rate_hz": self.rate, "freq_hz": self.freq,
                "gain_db": self.gain, "gain_max_db": self.gmax,
                "ifgr_equivalent_db": self.ifgr, "hw_timestamps": False}

    def close(self):
        try:
            self.dev.close()
        except Exception:
            pass


def tuner_steps(index=0):
    import ctypes
    from rtldirect import _lib
    d = ctypes.c_void_p()
    if _lib.rtlsdr_open(ctypes.byref(d), index) != 0:
        raise RuntimeError("rtlsdr_open failed")
    try:
        n = _lib.rtlsdr_get_tuner_gains(d, None)
        buf = (ctypes.c_int * n)()
        _lib.rtlsdr_get_tuner_gains(d, buf)
        return [v / 10.0 for v in buf[:n]]
    finally:
        _lib.rtlsdr_close(d)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--device", default="rtl-BBG0")
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--nfft", type=int, default=1 << 20)
    ap.add_argument("--capture-s", type=float, default=0.6)
    ap.add_argument("--ifgr-hi", type=float, default=40.0)
    ap.add_argument("--ifgr-lo", type=float, default=31.0)
    ap.add_argument("--linear-tol-db", type=float, default=2.5)
    ap.add_argument("--min-discriminant", type=float, default=6.0)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--f-lo", type=float, default=25e6)
    ap.add_argument("--f-hi", type=float, default=260e6)
    ap.add_argument("--points", type=int, default=48)
    ap.add_argument("--comb", type=float, default=None,
                    help="the comb frequency actually injected, Hz")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="rtlbands.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="RTL-SDR band scan, same chain as the RSPduo")
    a = ap.parse_args()

    nsamp = max(a.nfft, int(a.capture_s * a.rate))
    steps = tuner_steps(a.index)
    grid = np.linspace(a.f_lo, a.f_hi, a.points)
    print(f"  CONFIG DECLARED: {a.config!r} -- unverifiable by this script.")
    print(f"  dongle index {a.index} serial {serial_of(a.index)!r}, "
          f"{len(steps)} tuner steps {steps[0]:.1f}..{steps[-1]:.1f} dB")
    print(f"  {a.points} points {a.f_lo/1e6:.1f}-{a.f_hi/1e6:.0f} MHz, "
          f"{a.nfft/a.rate*1e3:.0f} ms analysed")

    pts = []
    with radio(a.who, a.what, device=a.device), open(a.out, "a") as fh:
        r = RtlAdapter(a.index, a.rate, grid[0], steps)
        try:
            print("\n      MHz     line dB   floor    discrim  ADCpk   gain step  linear")
            for fc in grid:
                got = r.set_freq_checked(float(fc))
                p = probe(r, got, a.nfft, nsamp, a.ifgr_hi, a.ifgr_lo,
                          a.linear_tol_db, a.reps, a.min_discriminant, a.comb)
                p["config"] = a.config; p["t"] = time.time(); p["radio"] = "rtl"
                p["comb_hz"] = a.comb
                pts.append(p)
                fh.write(json.dumps(p) + "\n"); fh.flush()
                if p.get("ok"):
                    print(f"   {p['fc']/1e6:8.3f}  {p['line_db']:8.2f}  "
                          f"{p['hi']['floor_db']:7.2f}  "
                          f"{(p['discriminant_db'] or float('nan')):7.2f}  "
                          f"{p['lo']['adc_peak']:5.3f}  "
                          f"{p['gain_step_db']:+8.2f}/{p['expected_step_db']:.1f}   "
                          f"{'yes' if p['linear'] else 'NO -- COMPRESSED'}"
                          f"{'' if p.get('grid_trusted') else '  [grid untrusted]'}")
                else:
                    print(f"   {p['fc']/1e6:8.3f}  -- {p.get('why')}")
        finally:
            r.close()
    good = [p for p in pts if p.get("ok") and p.get("linear") and p.get("grid_trusted")]
    print(f"\n  {len(good)}/{len(pts)} usable")
    print(f"  wrote {a.out}")


if __name__ == "__main__":
    main()
