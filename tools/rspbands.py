#!/usr/bin/env python3
r"""Find the RSPduo's RF preselect band boundaries by scanning the comb.

WHY A SCAN, AND WHY NOT THE DRIVER
----------------------------------
The RSPduo advertises "11 band filters" -- software-switched RF preselection that
the tuner picks from the LO frequency.  Where it switches matters to us, because
the filter sets how much of the comb's total power reaches the point inside the
receiver that compresses, and the compression budget is what the pad trade is
about.

The driver will not tell us.  The API defines per-band LNA table sizes
(RSPDUO_NUM_LNA_STATES 10, _AM 7, _LBAND 9), which looked like a free exact
probe -- retune, read `getGainRange("RFGR")`, watch it change.  MEASURED: it does
not change.  SoapySDRPlay3 reports a fixed 0..9 at every frequency from 1 MHz to
2 GHz, 254 points, zero transitions.  So the readback is not a probe, and the
boundaries have to be measured.

THE DISCRIMINATING IDEA
-----------------------
Scan RF at FIXED gain and measure the received comb line level.  Everything on the
injector side of the receiver -- the comb's own 1/f envelope, cable loss, the pad,
the antenna-port mismatch -- varies SMOOTHLY with frequency.  A preselect filter
switching is a STEP.  So a sharp discontinuity in level against RF can only be the
receiver, and a smooth slope says nothing either way.  Bisect each step to find
the boundary.

TWO GAINS AT EVERY POINT, BECAUSE A COMPRESSED POINT FAKES A STEP
-----------------------------------------------------------------
Each frequency is measured at two IFGR values that differ by a known amount.  In
the linear region the levels must differ by that amount.  Where they do not, the
receiver is compressing and the level is not a measure of what arrived -- and
since compression flattens the level, a band with MORE gain would read as a
plateau and its edges would read as steps that are not filter edges at all.  The
check costs one extra capture per point and makes the measurement self-validating.

Loss checking is deliberately relaxed here: blocks are short, so the wall-clock
check has no power (see docs/measurements/2026-09-18-rspduo-capture-path.md).
That is acceptable for this measurement ONLY because sample loss corrupts the
time axis -- it makes frequencies wrong, not amplitudes -- and this tool reads
amplitudes.  Do not copy the relaxation into anything that reports a frequency.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combcompress as cc
from radiolock import radio
from rspcap import Rsp
from rspclock import comb_guard


def level(r, fc, nfft, nsamp, reps=3, comb_hz=None):
    """Median on-grid comb line level, in the same dB units as combrun's P.

    MEDIAN OF SEVERAL BLOCKS, not one.  The received level toggles by ~5 dB
    block to block for reasons still unexplained
    (docs/measurements/2026-09-18-rspduo-capture-path.md), and this tool decides
    band edges by comparing levels between frequencies -- so a single-block
    outlier would manufacture an edge that is not there."""
    got = []
    for _ in range(reps):
        one = _level_once(r, fc, nfft, nsamp, comb_hz)
        if one["ok"]:
            got.append(one)
    if not got:
        return _level_once(r, fc, nfft, nsamp, comb_hz)
    got.sort(key=lambda d: d["line_db"])
    out = dict(got[len(got) // 2])
    out["n_reps_ok"] = len(got)
    out["line_db_spread"] = got[-1]["line_db"] - got[0]["line_db"]
    return out


def _level_once(r, fc, nfft, nsamp, comb_hz=None):
    x, rep = r.capture(nsamp)
    if x is None:
        return {"fc": fc, "ok": False, "why": "capture failed", "capture": rep}
    adc_peak = float(max(np.abs(x.real).max(), np.abs(x.imag).max()))
    Xc = np.fft.fftshift(np.fft.fft(np.asarray(x[:nfft], dtype=np.complex128)
                                    * np.hanning(nfft)))
    P = 20 * np.log10(np.abs(Xc) + 1e-20)
    del Xc, x
    floor = float(np.median(P))
    comb = float(comb_hz) if comb_hz else cc.COMB
    g = cc.fit_grid(P, fc, r.rate, nfft, comb=comb)
    if g is None:
        return {"fc": fc, "ok": False, "why": "no grid", "floor_db": floor,
                "adc_peak": adc_peak}
    S, b0, nline, rms = g
    bad = comb_guard(S * (r.rate / nfft), comb)
    if bad:
        return {"fc": fc, "ok": False, "why": bad, "floor_db": floor,
                "adc_peak": adc_peak}
    on, mid, non, nmid, _ = cc.on_and_mid(P, nfft, S, b0)
    if on is None:
        return {"fc": fc, "ok": False, "why": "no on-grid lines",
                "floor_db": floor, "adc_peak": adc_peak}
    return {"fc": fc, "ok": True, "line_db": float(on + floor),
            "floor_db": floor, "n_lines": int(nline), "adc_peak": adc_peak,
            "discriminant_db": float(on - mid) if mid is not None else None}


def probe(r, fc, nfft, nsamp, ifgr_hi, ifgr_lo, tol_db, reps=2, min_disc=6.0,
          comb_hz=None):
    """Measure at two gains and verify the receiver was linear at this frequency."""
    applied_hi = r.set_ifgr(ifgr_hi)          # more reduction = less signal
    a = level(r, fc, nfft, nsamp, reps, comb_hz)
    applied_lo = r.set_ifgr(ifgr_lo)
    b = level(r, fc, nfft, nsamp, reps, comb_hz)
    out = {"fc": fc, "hi": a, "lo": b,
           "ifgr_hi": ifgr_hi, "ifgr_lo": ifgr_lo,
           "ifgr_hi_applied": applied_hi, "ifgr_lo_applied": applied_lo}
    # The EXPECTED step comes from what the hardware applied, never from what we
    # asked for.  A radio that snaps to its own gain steps will quietly use a
    # different number, and a linearity check against the request would then pass
    # or fail for the wrong reason.
    expect = applied_hi - applied_lo
    if abs(expect) < 1.0:
        out["ok"] = False
        out["why"] = (f"the two gain settings landed on the SAME applied value "
                      f"({applied_hi}) -- the linearity check proves nothing")
        return out
    if a["ok"] and b["ok"]:
        step = b["line_db"] - a["line_db"]
        out["gain_step_db"] = step
        out["expected_step_db"] = expect
        out["linear"] = abs(step - expect) <= tol_db
        # report the level referred to the HIGH-reduction (safe) setting
        out["line_db"] = a["line_db"]
        out["discriminant_db"] = a["discriminant_db"]
        d = a["discriminant_db"]
        out["grid_trusted"] = (d is not None and d >= min_disc)
        out["ok"] = True
        if not out["grid_trusted"]:
            out["why"] = f"discriminant {d:.1f} dB < {min_disc:.1f}: grid not on the comb"
    else:
        out["ok"] = False
        out["why"] = a.get("why") or b.get("why")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--devargs", default="driver=sdrplay")
    ap.add_argument("--rate", type=float, default=2e6)
    ap.add_argument("--nfft", type=int, default=1 << 18)
    ap.add_argument("--capture-s", type=float, default=0.30)
    ap.add_argument("--ifgr-hi", type=float, default=59.0)
    ap.add_argument("--ifgr-lo", type=float, default=50.0)
    ap.add_argument("--linear-tol-db", type=float, default=1.5)
    ap.add_argument("--f-lo", type=float, default=2e6)
    ap.add_argument("--f-hi", type=float, default=1000e6)
    ap.add_argument("--points", type=int, default=200)
    ap.add_argument("--log-grid", action="store_true",
                    help="space points logarithmically (default: LINEAR). "
                         "Linear is right here: a filter edge sits at a "
                         "frequency, and antenna/cable standing-wave ripple is "
                         "periodic in linear frequency, so linear spacing keeps "
                         "the confounder at a constant period instead of "
                         "smearing it across the scan.")
    ap.add_argument("--min-discriminant", type=float, default=6.0,
                    help="reject a point whose grid fit is not convincingly on "
                         "the comb.  A discriminant near or below zero means the "
                         "grid landed on the MIDPOINTS, and its 'line level' is "
                         "then a noise level wearing the right name.")
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--step-db", type=float, default=3.0,
                    help="a level jump larger than this, against the local trend, "
                         "is treated as a candidate filter edge")
    ap.add_argument("--refine-khz", type=float, default=200.0,
                    help="bisect each candidate edge to this resolution; 0 = skip")
    ap.add_argument("--comb", type=float, default=None,
                    help="the comb frequency actually injected, Hz. Set it "
                         "explicitly; a wrong value hides inside the fitted scale.")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="rspbands.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="RSPduo preselect band edges from the comb")
    a = ap.parse_args()

    nsamp = max(a.nfft, int(a.capture_s * a.rate))
    grid = (np.geomspace(a.f_lo, a.f_hi, a.points) if a.log_grid
            else np.linspace(a.f_lo, a.f_hi, a.points))
    print(f"  CONFIG DECLARED: {a.config!r} -- unverifiable by this script.")
    print(f"  {a.points} points {a.f_lo/1e6:.1f}-{a.f_hi/1e6:.0f} MHz, "
          f"IFGR {a.ifgr_hi:.0f} and {a.ifgr_lo:.0f}, "
          f"{a.nfft/a.rate*1e3:.0f} ms analysed")

    pts = []
    with radio(a.who, a.what, resource=a.devargs), open(a.out, "a") as fh:
        r = Rsp(a.devargs, rate=a.rate, freq=grid[0], ifgr=a.ifgr_hi, rfgr=0.0)
        try:
            print("\n      MHz     line dB   floor    discrim  ADCpk   gain step  linear")
            for fc in grid:
                got = r.set_freq_checked(fc)
                p = probe(r, got, a.nfft, nsamp, a.ifgr_hi, a.ifgr_lo,
                          a.linear_tol_db, a.reps, a.min_discriminant, a.comb)
                p["config"] = a.config; p["comb_hz"] = a.comb
                p["t"] = time.time()
                pts.append(p)
                fh.write(json.dumps(p) + "\n"); fh.flush()
                if p["ok"]:
                    print(f"   {p['fc']/1e6:8.3f}  {p['line_db']:8.2f}  "
                          f"{p['hi']['floor_db']:7.2f}  "
                          f"{(p['discriminant_db'] or float('nan')):7.2f}  "
                          f"{p['lo']['adc_peak']:5.3f}  "
                          f"{p['gain_step_db']:+8.2f}   "
                          f"{'yes' if p['linear'] else 'NO -- COMPRESSED'}"
                          f"{'' if p.get('grid_trusted') else '  [grid untrusted]'}")
                else:
                    print(f"   {p['fc']/1e6:8.3f}  {'-- ' + str(p.get('why')):>40}")

            good = [p for p in pts if p["ok"] and p["linear"] and p.get("grid_trusted")]
            print(f"\n  {len(good)}/{len(pts)} points usable "
                  f"({sum(1 for p in pts if p['ok'] and not p['linear'])} compressed, "
                  f"{sum(1 for p in pts if p['ok'] and p['linear'] and not p.get('grid_trusted'))}"
                  f" untrusted grid, "
                  f"{sum(1 for p in pts if not p['ok'])} no grid)")
            if len(good) < 4:
                print("  too few usable points to look for edges")
                return

            f = np.array([p["fc"] for p in good])
            L = np.array([p["line_db"] for p in good])
            # A filter edge is a step AGAINST THE LOCAL TREND.  The comb envelope
            # and every cable loss vary smoothly in log frequency, so compare each
            # gap to the median gap of its neighbours rather than to zero.
            d = np.diff(L)
            # Judge each gap against its LOCAL neighbourhood, not against the
            # whole scan.  The received level has real large-scale structure --
            # measured, repeatable to <2 dB -- so a global median of |diff| is
            # itself ~10 dB and no step can ever exceed 3x it.  A filter edge is
            # a gap that is large COMPARED WITH THE GAPS AROUND IT.
            w = 9
            loc = np.array([np.median(np.abs(d[max(0, i - w):i + w + 1]))
                            for i in range(len(d))])
            cand = [i for i in range(len(d))
                    if abs(d[i]) > max(a.step_db, 4 * loc[i])]
            med = float(np.median(np.abs(d)))
            print(f"  median |level change| between adjacent points: {med:.2f} dB "
                  f"(spacing {(f[1]-f[0])/1e6:.2f} MHz)")
            if not cand:
                print("  NO STEP found above the threshold -- no evidence of a "
                      "filter edge at this scan resolution.")
                return
            print(f"\n  {len(cand)} candidate edge(s):")
            for i in cand:
                print(f"    between {f[i]/1e6:8.3f} and {f[i+1]/1e6:8.3f} MHz: "
                      f"{d[i]:+.2f} dB   (local median gap {loc[i]:.2f} dB)")

            if a.refine_khz <= 0:
                return
            print(f"\n  bisecting each to {a.refine_khz:.0f} kHz "
                  f"(level midway between the two sides decides which side we are on)")
            for i in cand:
                lo_f, hi_f = f[i], f[i + 1]
                lo_L, hi_L = L[i], L[i + 1]
                mid_L = 0.5 * (lo_L + hi_L)
                lo_is_high = lo_L > hi_L
                while (hi_f - lo_f) > a.refine_khz * 1e3:
                    m = 0.5 * (lo_f + hi_f)
                    got = r.set_freq_checked(m)
                    p = probe(r, got, a.nfft, nsamp, a.ifgr_hi, a.ifgr_lo,
                              a.linear_tol_db, a.reps, a.min_discriminant, a.comb)
                    p["config"] = a.config; p["comb_hz"] = a.comb; p["t"] = time.time(); p["bisect"] = True
                    fh.write(json.dumps(p) + "\n"); fh.flush()
                    if not (p["ok"] and p.get("grid_trusted")):
                        print(f"     {m/1e6:.3f} MHz unusable ({p.get('why')}) "
                              "-- abandoning this edge")
                        break
                    on_low_side = (p["line_db"] > mid_L) == lo_is_high
                    if on_low_side:
                        lo_f = m
                    else:
                        hi_f = m
                else:
                    print(f"    EDGE at {0.5*(lo_f+hi_f)/1e6:9.4f} MHz "
                          f"+-{(hi_f-lo_f)/2e3:.0f} kHz   "
                          f"({lo_L:.1f} -> {hi_L:.1f} dB)")
        finally:
            r.close()
    print(f"\n  wrote {a.out}")


if __name__ == "__main__":
    main()
