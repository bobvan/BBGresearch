#!/usr/bin/env python3
"""Does the comb manufacture the AM census's shared-offset families? Toggle it and find out.

THE CLAIM UNDER TEST. The 2026-09-20 AM census found 38 "carriers" of which 2 were real. Four
artefacts shared |offset| 739.97 Hz at sd 70.78-70.80 -- impossible for four transmitters -- and
all four sit at `f mod 32000 = 16000`, exactly MID-GRID. A second family, 710 and 570 kHz, shares
|offset| ~585 at mod 6000 / 26000, mirror positions about a comb line. The diagnosis was "the
comb", but the census ran the comb into an X310 BasicRX, so "a BasicRX spur" predicts the same
disappearance when the comb is removed. This separates them: arm the comb into an RTL-SDR, which
shares no hardware with BasicRX, and see if the families come back.

THREE PRE-REGISTERED TESTS, in decreasing order of how much I trust them.

 1. STRUCTURAL -- does the artefact exist at all, and is it ours?  Channels sharing
    `f mod 32000` share an offset far inside their own sd with the comb ON and not with it OFF.
    The TOGGLE is the validation: same code, same data path, same band, same minute.

 2. WINDOW-WIDTH -- and this one can kill BOTH sign models below.  The nearest comb line to the
    6000/26000 family is 6 kHz away, FAR OUTSIDE a +-1500 Hz search window.  An argmax cannot be
    dragged toward something it cannot see; leakage from that line rises monotonically across the
    whole window, so a leakage-pull argmax lands on the window EDGE, giving |offset| = W.  So:
      * |offset| tracks W            -> the number is set by the SEARCH, not by the signal, and
                                        585/740 are properties of the census's window width.
      * |offset| flat in W           -> there is a real feature at a fixed frequency, and the
                                        sign models are describing something.
    Re-analysing one capture at many W costs nothing.  SETTLED SYNTHETICALLY BEFORE THE RUN:
    an argmax over a window containing only noise has sd = W/sqrt(3) -- 890 Hz at W=1500,
    355 Hz even at W=600 (measured over 400 realisations).  The census sds are 38.6 and
    70.8 Hz, ~23x tighter, so the artefact is NOT a wandering argmax and NOT a window edge:
    there is a STABLE spectral feature sitting at a fixed offset, repeatable block to block.
    That is a real constraint neither sign model supplies, and it was fixed before any data.
    The two families' magnitudes also differ (585 vs 740), which one window edge cannot give.

 3. SIGN -- a crucial experiment between two ONE-parameter models, on channels nobody has
    measured.  The census sampled one diagonal of the parity x side square, so both models fit
    its two points exactly and are degenerate there:
      PARITY model  sign = floor parity.  (This is what the lead's predicted table actually is:
                    a multiplicative parity x side is CONSTANT across both census points, whose
                    signs are opposite, so it fits neither -- the side term is inert.)
      SIDE model    sign = which side of the nearest comb line the channel sits on.  (This is
                    the lead's stated MECHANISM, and it contradicts their own table.)
    They disagree on eight channels, none in the census:
      mod  6000, ODD  -- 550,  870, 1190, 1510   parity says +585, side says -585
      mod 26000, EVEN -- 730, 1050, 1370, 1690   parity says -585, side says +585
    890 kHz (mod 26000, odd) is the internal control: both models say +585, and the census called
    890 REAL on a 40 dB carrier.  If 890 goes artefact with the comb armed, the comb is capturing
    even strong carriers and every comparison here shifts.

WHY ONE TUNING.  fc = 1115 kHz at 2.4 MS/s spans 530-1700 kHz entire (+-585 kHz), so all 16
diagnostic channels are measured SIMULTANEOUSLY, same gain, same minute, same LO -- the census
retuned, and a retune between channels is a free variable this does not have.  1115 is off the
10 kHz raster so no channel sits on DC.

FRAME.  The comb sits on the RF grid, not the baseband grid.  With `fc mod 32000 != 0` the whole
family is displaced in baseband and a grid test run in baseband returns a confident ZERO -- Caleb
hit exactly that.  Every frequency here is RF, converted through the LO READBACK
(`rtlsdr_get_center_freq`) rather than the request.  The readback is integer Hz, so up to 0.5 Hz
of frame error is unreported; that is common-mode across all channels in a capture and cannot
move a sign.

ASYMMETRY, REGISTERED IN ADVANCE.  The census's own code is gone from disk; this re-implements
its search from prose.  A POSITIVE is strong.  A NEGATIVE is weak and must be reported as "not
reproduced by a re-implementation", never as "the comb is exonerated".
"""
import sys, os, time, argparse, json
import numpy as np
sys.path.insert(0, "/home/bob")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import require_signals as RS
from radiolock import radio as _radio
from rtldirect import Rtl, serial_of, _lib

COMB = 32000.0
RASTER = 10000.0
WIDTHS = (400.0, 600.0, 800.0, 1100.0, 1500.0, 2000.0)   # test 2: the window sweep
MASK_HZ = 150.0          # the census's exclusion around comb lines and their PM sidebands
PM_HZ = 4460.0           # SYSTIM tick sidebands, measured on this bench

# the diagnostic set: 8 discriminating corners + 890 control + 4 mid-grid + 2 census points
DIAG = {550:"6k/odd", 870:"6k/odd", 1190:"6k/odd", 1510:"6k/odd",
        730:"26k/even", 1050:"26k/even", 1370:"26k/even", 1690:"26k/even",
        890:"26k/odd CTRL", 710:"6k/even CENSUS", 570:"26k/odd CENSUS",
        560:"mid-grid", 720:"mid-grid", 880:"mid-grid", 1040:"mid-grid",
        1200:"mid-grid", 1360:"mid-grid", 1520:"mid-grid", 1680:"mid-grid"}


def predict(f_hz):
    """Both one-parameter models' predicted sign, for the pre-registration record."""
    fl = int(f_hz // COMB); m = f_hz - fl * COMB
    parity = +1 if fl % 2 else -1
    side = -1 if m < COMB / 2 else +1          # nearest line below -> pull negative
    return fl, m, parity, side


def channels(lo_hz, hi_hz):
    return [float(f) for f in np.arange(530e3, 1701e3, RASTER) if lo_hz < f < hi_hz]


def spectrum(x, rate):
    n = 1 << int(np.floor(np.log2(x.size)))
    x = np.asarray(x[:n], dtype=np.complex128)          # float32 collapse: force f64
    X = np.fft.fft(x * np.hanning(n))
    return (X.real**2 + X.imag**2), rate / n, n


def search(P, binhz, n, lo, f, width):
    """Census search at half-width `width`, census +-150 Hz mask, ALL IN RF.

    Returns (offset_hz, at_edge, frac_masked) or None."""
    bb = f - lo                                          # RF -> baseband via the READBACK lo
    k0 = int(round(bb / binhz))
    hw = max(int(width / binhz), 3)
    idx = np.arange(k0 - hw, k0 + hw + 1)
    rf = lo + idx * binhz                                # signed bins; no wrap at these offsets
    cand = P[idx % n].copy()
    d = np.abs(rf - np.round(rf / COMB) * COMB)
    masked = (d < MASK_HZ) | (np.abs(d - PM_HZ) < MASK_HZ) | (np.abs(d - (COMB - PM_HZ)) < MASK_HZ)
    cand[masked] = 0.0
    if not cand.any():
        return None
    m = int(np.argmax(cand))
    return float(rf[m] - f), bool(m <= 1 or m >= cand.size - 2), float(masked.mean())


def run(dev, serial, fc, gain, nblk, secs, rate, sdpout, arm):
    idx = next(i for i in range(_lib.rtlsdr_get_device_count()) if serial_of(i) == serial)
    (RS.arm(dev, 1, 1, COMB, sdpout=sdpout) if arm else RS.off(dev, 1, 1, sdpout=sdpout))
    time.sleep(1.5)
    per = {}; lo_seen = None; combdb = []
    for b in range(nblk):
        RX = Rtl(index=idx, rate=rate, freq=fc, direct=2, gain=gain)
        try:
            x, rep = RX.capture(int(rate * secs)); lo = float(RX.freq)
        finally:
            RX.close()
        lo_seen = lo
        combdb.append(float(RS.comb_grid_db(x, rate, COMB)))
        P, binhz, n = spectrum(x, rate)
        for f in channels(lo - 1.0e6, lo + 1.0e6):
            for w in WIDTHS:
                r = search(P, binhz, n, lo, f, w)
                if r:
                    per.setdefault((f, w), []).append(r)
    return per, lo_seen, combdb


def summarise(per):
    out = {}
    for (f, w), v in per.items():
        if len(v) < 4:
            continue
        offs = np.array([a for a, _, _ in v])
        out[f"{int(f)}|{int(w)}"] = dict(
            med=float(np.median(offs)), sd=float(np.std(offs)), n=len(offs),
            edge=float(np.mean([e for _, e, _ in v])), masked=float(np.mean([m for *_, m in v])))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default="BBG0")
    ap.add_argument("--fc", type=float, default=1115e3)
    ap.add_argument("--gain", type=float, default=40.2)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--blocks", type=int, default=24)
    ap.add_argument("--secs", type=float, default=2.0)
    ap.add_argument("--ptp-dev", dest="dev", default="/dev/ptp0")
    ap.add_argument("--leave", choices=("on", "off"), default="on", help="comb state on exit")
    ap.add_argument("--out", default="/home/bob/am_comb_coincidence.json")
    A = ap.parse_args()
    sd_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdpout.py")

    print("PRE-REGISTERED sign predictions (written before the capture):")
    for f in sorted(DIAG):
        fl, m, par, side = predict(f * 1000.0)
        tag = DIAG[f]
        if m in (6000.0, 26000.0):
            print(f"  {f:5d} kHz {tag:16s} floor {fl:3d} mod {int(m):6d}  "
                  f"parity:{par:+d}585  side:{side:+d}585  "
                  f"{'<-- DISCRIMINATES' if par != side else 'agree'}")
        else:
            print(f"  {f:5d} kHz {tag:16s} floor {fl:3d} mod {int(m):6d}  (mid-grid)")

    # TWO locks. The receiver lock protects the dongle; the comb lock protects EVERYONE
    # ELSE'S capture from me arming SDP1, which injects into the shared splitter. Holding
    # only the dongle would let me silently put 71 comb lines into a neighbouring
    # "comb-free" run with no error raised anywhere.
    with _radio("bbgresearch-survey-11", "AM comb-coincidence test: toggling SDP1",
                device="comb"), \
         _radio("bbgresearch-survey-11", "AM comb-coincidence test, SDP1 toggled",
                resource=f"rtl={A.serial}"):
        t0 = time.time(); print(f"\n  WINDOW OPEN  {t0:.3f}", flush=True)
        res = {}
        try:
            for tag, arm in (("OFF1", False), ("ON", True), ("OFF2", False)):
                per, lo, cdb = run(A.dev, A.serial, A.fc, A.gain, A.blocks, A.secs,
                                   A.rate, sd_, arm)
                res[tag] = summarise(per)
                res[tag + "_lo"] = lo
                res[tag + "_combdb"] = [float(np.median(cdb)), float(np.std(cdb))]
                print(f"  {tag:5s} lo readback {lo:.1f} Hz   comb on-vs-mid "
                      f"{np.median(cdb):+6.2f} dB   ({len(res[tag])} channel-widths)", flush=True)
        finally:
            (RS.arm(A.dev, 1, 1, COMB, sdpout=sd_) if A.leave == "on"
             else RS.off(A.dev, 1, 1, sdpout=sd_))
            t1 = time.time()
            print(f"  WINDOW CLOSE {t1:.3f}  ({t1-t0:.0f} s) -- SDP1 toggled in this span; "
                  f"left {A.leave}", flush=True)
        res["_meta"] = dict(fc=A.fc, gain=A.gain, rate=A.rate, blocks=A.blocks, secs=A.secs,
                            widths=list(WIDTHS), mask_hz=MASK_HZ, pm_hz=PM_HZ, comb=COMB)
        json.dump(res, open(A.out, "w"), indent=1)
        print(f"  wrote {A.out}")
