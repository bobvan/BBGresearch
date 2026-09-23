#!/usr/bin/env python3
r"""RSPduo sample-clock ratio and LO offset, measured against the injected comb.

WHAT THIS ANSWERS
-----------------
1. **Is the RSPduo's reported sample rate its actual sample rate?**  Wall-clock
   arithmetic said "2 MS/s +/- 2000 ppm" and cannot do better
   (`docs/measurements/2026-09-18-rspduo-capture-path.md`).  The comb is a GNSS-
   disciplined ruler, so it answers the same question ~1e6 times more sharply.
2. **How much LO offset does this receiver apply, and does it depend on RF?**
   The RTL-SDR's apparent 28 ppm turned out to be 99.7% LO offset (-14.8 kHz) and
   only 0.07 ppm crystal ([[rtlsdr-lo-offset-not-clock]]).  The RSPduo has a real
   analog tuner, so the same separation has to be done for it -- and a receiver
   with no reference input is exactly the case comb+PPS injection exists for.

THE ESTIMATOR IS DELIBERATELY THE DONGLE'S, UNCHANGED
-----------------------------------------------------
`zp_spectrum`, `peak_at` and `clock_ratio` are imported from `combrun`, not
reimplemented.  Those carry, in their own docstrings, the corrections this
project paid for: float64 throughout (float32 collapses the answer to a 32 Hz
raster and reports it as a standard deviation of exactly 0.0 mHz), log-magnitude
zero-padded interpolation rather than Jacobsen, harmonic numbers indexed off the
grid rather than 41 independent roundings, parity fitting for two interleaved
64 kHz combs, and a robust trim.  A receiver comparison is only a comparison if
the analysis is identical, so the only thing that changes here is the radio.

THE MODEL
---------
    f_apparent(n) = [LO_rep - LO_act/r]  +  (32000/r) * n
                     \_____ intercept ____/   \__ slope __/

Slope gives the sample-clock ratio r and is immune to the LO offset; intercept
gives the offset.  Fitting r as the mean of n*32000/f instead folds the LO offset
into r and makes it come out frequency-dependent -- one oscillator, two answers.

READ THE CAPTURE REPORT BEFORE THE FIT
--------------------------------------
Blocks are captured at >= 2 s so the wall-clock loss check has power, then the
first `nfft` samples are analysed.  A block whose capture was not clean is
reported and EXCLUDED -- sample loss corrupts the time axis, so every frequency
derived from it is wrong but entirely plausible.
"""
import argparse, json, math, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combcompress as cc
from combrun import zp_spectrum, peak_at, clock_ratio, COMB_HZ
from radiolock import radio
from rspcap import Rsp


# How far the MEASURED grid spacing may differ from the DECLARED comb frequency
# before we refuse the block.  A wrong comb frequency is the failure this guard
# exists for: it does not throw an error, it hides inside the fitted scale and
# comes back as a clean, precise, wrong clock ratio (`comb-frequency-choice`
# records 64 kHz reading as a silent +64 ppm).  The coarse grid resolves the
# spacing to ~1 part in 10^3, so 5% is loose enough never to fire on a real fit
# and tight enough to catch a comb that is not the one we were told.
COMB_MISMATCH_FRAC = 0.05


def comb_guard(spacing_hz, comb_hz):
    """Refuse a fit whose measured spacing is not the comb we were told about.

    Returns None if consistent, else a string saying what was found.
    """
    if not spacing_hz or not comb_hz:
        return "no spacing or no declared comb frequency"
    err = abs(spacing_hz - comb_hz) / comb_hz
    if err > COMB_MISMATCH_FRAC:
        return (f"declared comb {comb_hz:.1f} Hz but the grid measures "
                f"{spacing_hz:.1f} Hz ({err*1e2:.1f}% out) -- refusing rather "
                f"than folding the difference into the fitted scale")
    return None


def analyse(x, fc, rate, nfft, comb_hz=None):
    """One block -> grid fit + two-parameter clock/LO fit.  Same path as combrun."""
    if len(x) < nfft:
        return {"error": f"block too short: {len(x)} < {nfft}"}
    # Clipping evidence FIRST, on the raw block, because every level number below
    # is meaningless if the ADC was against the rail.
    adc_peak = float(max(np.abs(x.real).max(), np.abs(x.imag).max()))
    clip_frac = float(np.mean((np.abs(x.real) >= 0.999) | (np.abs(x.imag) >= 0.999)))
    # P MUST BE IN dB, exactly as combrun.block() builds it.  fit_grid ->
    # pick_lines thresholds at `median + 12`, and on_and_mid subtracts a median:
    # both are dB statements.  Handed linear magnitude they still "work" and
    # still return a grid -- the threshold just becomes median+12 in linear
    # units, which accepts almost every local maximum -- and on_and_mid then
    # reports a discriminant of 2612 dB.  That absurd number was the only
    # visible symptom; the grid itself looked healthy.
    Xc = np.fft.fftshift(np.fft.fft(np.asarray(x[:nfft], dtype=np.complex128)
                                    * np.hanning(nfft)))
    P = 20 * np.log10(np.abs(Xc) + 1e-20)
    del Xc
    binhz = rate / nfft
    comb = float(comb_hz) if comb_hz else COMB_HZ
    out = {"floor_db": float(np.median(P)), "binhz": binhz,
           "adc_peak": adc_peak, "clip_frac": clip_frac, "comb_hz": comb}

    g = cc.fit_grid(P, fc, rate, nfft, comb=comb)
    if g is None:
        out["comb"] = None
        out["why"] = "no grid found"
        return out
    S, b0, nline, rms = g
    sp = S * binhz
    bad = comb_guard(sp, comb)
    if bad:
        out["comb"] = None
        out["why"] = bad
        return out
    on, mid, non, nmid, _ = cc.on_and_mid(P, nfft, S, b0)
    del P
    Pz, Lz, nz = zp_spectrum(x[:nfft])
    cr = clock_ratio(Pz, Lz, nz, fc, rate, S, b0, binhz, comb_hz=comb)
    del Pz, Lz
    out["comb"] = {
        "spacing_hz": sp, "resid_hz": rms * binhz, "n_lines": nline,
        "on_db": on, "mid_db": mid,
        # ABSOLUTE line level, not line-over-floor.  on_and_mid subtracts the
        # median, which is right for a discriminant and wrong for a gain
        # transfer curve: compression is a departure from 1 dB/dB in the LINE
        # level, and if the floor compresses too the ratio hides it.
        "line_abs_db": (on + out["floor_db"]) if on is not None else None,
        "mid_abs_db": (mid + out["floor_db"]) if mid is not None else None,
        "discriminant_db": (on - mid) if (on is not None and mid is not None) else None,
        "fit_ok": bool(cc.fit_ok({"spacing_hz": sp, "resid_hz": rms * binhz,
                                  "n_lines": nline})),
    }
    if cr:
        out["comb"].update({
            "r_clock": cr["r"], "ppm": (cr["r"] - 1) * 1e6,
            "lines_used": cr["n_used"], "n_trimmed": cr["n_trimmed"],
            "parity": cr["parity"], "fit_resid_hz": cr["fit_resid_hz"],
            "lo_err_hz": cr["lo_err_hz"], "interferer": cr["interferer"],
            "intercept_hz": cr.get("intercept_hz"),
            "r_abs": cr["r_abs"], "ppm_abs": (cr["r_abs"] - 1) * 1e6,
            "r_scatter_ppm": cr["scatter_ppm"], "r_sem_ppm": cr["sem_ppm"],
        })
    return out


def summarise(rows, label):
    """Mean and spread across blocks.  A single block is a sample, not a result."""
    ok = [r for r in rows if r.get("comb") and r["comb"].get("ppm") is not None]
    if not ok:
        return None
    ppm = np.array([r["comb"]["ppm"] for r in ok])
    lo = np.array([r["comb"]["lo_err_hz"] for r in ok
                   if r["comb"].get("lo_err_hz") is not None])
    res = np.array([r["comb"]["fit_resid_hz"] for r in ok])
    return {"label": label, "n_blocks": len(ok),
            "ppm_mean": float(ppm.mean()), "ppm_sd": float(ppm.std()),
            "ppm_sem": float(ppm.std() / math.sqrt(len(ppm))) if len(ppm) > 1 else None,
            "lo_err_hz_mean": float(lo.mean()) if len(lo) else None,
            "lo_err_hz_sd": float(lo.std()) if len(lo) else None,
            "fit_resid_hz_median": float(np.median(res)),
            "parities": sorted({r["comb"]["parity"] for r in ok}),
            "discriminant_db_median": float(np.median(
                [r["comb"]["discriminant_db"] for r in ok
                 if r["comb"].get("discriminant_db") is not None] or [float("nan")])),
            }


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--devargs", default="driver=sdrplay")
    ap.add_argument("--freqs", default="10e6,80e6,190e6,521e6",
                    help="comma-separated RF centres")
    ap.add_argument("--rate", type=float, default=2e6)
    ap.add_argument("--bandwidth", type=float, default=None)
    ap.add_argument("--antenna", default=None)
    ap.add_argument("--ifgr", default="40",
                    help="IF gain REDUCTION in dB, comma-separated to sweep "
                         "(LARGER = LESS signal).  Stay above ~26: IFGR 20 "
                         "measured a peak of 0.86 full scale and is already "
                         "compressed, so it cannot anchor a transfer curve.")
    ap.add_argument("--rfgr", default="0",
                    help="RF gain reduction / LNA state, comma-separated to sweep")
    ap.add_argument("--comb", type=float, default=COMB_HZ,
                    help="the comb frequency actually being injected, in Hz. "
                         "SET THIS EXPLICITLY on any path that assumes 32 kHz: a "
                         "wrong value does not fail, it hides inside the fitted "
                         "scale and returns a clean wrong clock ratio.")
    ap.add_argument("--config", default=None,
                    help="what is physically in the RF chain, e.g. 'pad13'. "
                         "Recorded verbatim; the script cannot verify it, and a "
                         "wrong label is indistinguishable from a wrong result.")
    ap.add_argument("--blocks", type=int, default=5)
    ap.add_argument("--nfft", type=int, default=1 << 20)
    ap.add_argument("--capture-s", type=float, default=2.2,
                    help="capture length; >=2 s so the wall-clock loss check has power")
    ap.add_argument("--out", default="rspclock.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="RSPduo clock ratio and LO offset vs the comb")
    a = ap.parse_args()

    freqs = [float(v) for v in a.freqs.split(",")]
    ifgrs = [float(v) for v in str(a.ifgr).split(",")]
    rfgrs = [float(v) for v in str(a.rfgr).split(",")]
    nsamp = max(a.nfft, int(a.capture_s * a.rate))
    sweeping = (len(ifgrs) > 1 or len(rfgrs) > 1)
    if a.config is None:
        print("  NO --config GIVEN.  Rows will be unlabelled, and an unlabelled "
              "row cannot be A/B'd against a pad change later.")
    else:
        print(f"  CONFIG DECLARED: {a.config!r} -- unverifiable by this script.")

    print(f"  comb {a.comb:.0f} Hz · rate {a.rate/1e6:.3f} MS/s · nfft {a.nfft} "
          f"({a.nfft/a.rate*1e3:.0f} ms analysed of {nsamp/a.rate*1e3:.0f} ms captured)")
    print(f"  IFGR {a.ifgr} dB (a REDUCTION), RFGR {a.rfgr}")

    summaries = []
    with radio(a.who, a.what, resource=a.devargs), open(a.out, "a") as fh:
        for fc_req in freqs:
            r = Rsp(a.devargs, rate=a.rate, freq=fc_req, bandwidth=a.bandwidth,
                    antenna=a.antenna, ifgr=ifgrs[0], rfgr=rfgrs[0])
            try:
                fc = r.freq          # what the tuner reports, not what we asked
                print(f"\n  == {fc/1e6:.3f} MHz (requested {fc_req/1e6:.3f}) · "
                      f"bw {r.bandwidth/1e6:.3f} MHz · {r.antenna} ==")
                if sweeping:
                    print("   IFGR RFGR  line dB  mid dB  discrim  ADCpk  clip%  "
                          "resid Hz       ppm       LO Hz")
                for ifgr in ifgrs:
                  for rfgr in rfgrs:
                    r.set_ifgr(ifgr); r.set_rfgr(rfgr)
                    cond = r.conditions()
                    cond["config"] = a.config
                    rows = []
                    for i in range(a.blocks):
                        x, rep = r.capture(nsamp)
                        if x is None or not rep["clean"]:
                            print(f"   IFGR {r.ifgr:4.0f} blk {i}: CAPTURE NOT CLEAN"
                                  f" -- excluded  "
                                  f"{ {k: rep[k] for k in ('received','overflows','timeouts','rate_check')} }")
                            fh.write(json.dumps({"t": time.time(), "fc": fc,
                                                 "conditions": cond, "capture": rep,
                                                 "excluded": True}) + "\n")
                            continue
                        res = analyse(x, fc, r.rate, a.nfft, a.comb)
                        del x
                        rows.append(res)
                        fh.write(json.dumps({"t": time.time(), "fc": fc,
                                             "conditions": cond, "capture": rep,
                                             "analysis": res}) + "\n")
                        fh.flush()
                        c = res.get("comb")
                        if sweeping:
                            if not c or c.get("line_abs_db") is None:
                                print(f"   {r.ifgr:4.0f} {r.rfgr:4.0f}   "
                                      f"{'-- no grid --':>36}  "
                                      f"{res.get('adc_peak', float('nan')):5.3f}  "
                                      f"{res.get('clip_frac', 0)*100:5.2f}")
                            else:
                                print(f"   {r.ifgr:4.0f} {r.rfgr:4.0f}  "
                                      f"{c['line_abs_db']:7.2f} {c['mid_abs_db']:7.2f}  "
                                      f"{c['discriminant_db']:7.2f}  "
                                      f"{res['adc_peak']:5.3f}  {res['clip_frac']*100:5.2f}  "
                                      f"{(c.get('fit_resid_hz') or float('nan')):8.3f}  "
                                      f"{(c.get('ppm') if c.get('ppm') is not None else float('nan')):+8.4f}  "
                                      f"{(c.get('lo_err_hz') if c.get('lo_err_hz') is not None else float('nan')):+10.1f}")
                        elif not c:
                            print(f"   blk {i}: {res.get('why', 'no comb')}")
                        elif c.get("ppm") is None:
                            print(f"   blk {i}: grid found ({c['n_lines']} lines, "
                                  f"resid {c['resid_hz']:.2f} Hz) but the line fit failed")
                        else:
                            itf = c.get("interferer")
                            print(f"   blk {i}: clock {c['ppm']:+10.4f} ppm   "
                                  f"LO {c['lo_err_hz']:+10.1f} Hz   "
                                  f"resid {c['fit_resid_hz']:7.3f} Hz   "
                                  f"{c['lines_used']:2d} lines ({c['parity']}, "
                                  f"{c['n_trimmed']} trimmed)   "
                                  f"discrim {c['discriminant_db']:.1f} dB"
                                  + (f"   [interferer {itf['spacing_hz']:.0f} Hz @ "
                                     f"{itf['level_rel_db']:+.1f} dB]" if itf else ""))
                    lab = (f"{fc/1e6:.3f} MHz  IFGR {r.ifgr:.0f}  RFGR {r.rfgr:.0f}"
                           if sweeping else f"{fc/1e6:.3f} MHz")
                    sm = summarise(rows, lab)
                    if sm:
                        sm["config"] = a.config
                        sm["ifgr"] = r.ifgr
                        sm["rfgr"] = r.rfgr
                        sm["fc"] = fc
                        lv = [x["comb"]["line_abs_db"] for x in rows
                              if x.get("comb") and x["comb"].get("line_abs_db") is not None]
                        pk = [x["adc_peak"] for x in rows if "adc_peak" in x]
                        cl = [x["clip_frac"] for x in rows if "clip_frac" in x]
                        sm["line_abs_db_mean"] = float(np.mean(lv)) if lv else None
                        sm["floor_db_mean"] = float(np.mean(
                            [x["floor_db"] for x in rows if "floor_db" in x])) or None
                        sm["adc_peak_max"] = float(np.max(pk)) if pk else None
                        sm["clip_frac_max"] = float(np.max(cl)) if cl else None
                        summaries.append(sm)
                        fh.write(json.dumps({"t": time.time(), "summary": sm}) + "\n")
            finally:
                r.close()

    if summaries and sweeping:
        print(f"\n  GAIN TRANSFER (config {a.config!r}, {a.comb:.0f} Hz comb, "
              f"{a.nfft/a.rate*1e3:.0f} ms analysed)")
        print("  THE COMPRESSION TEST IS THE SLOPE OF line_abs_db AGAINST -IFGR.")
        print("  In the linear region it is 1.00 dB/dB.  The discriminant is NOT a")
        print("  compression detector: compression products of a comb land ON the")
        print("  grid, so they raise the lines and the discriminant together.")
        by_fc = {}
        for s in summaries:
            by_fc.setdefault(s["fc"], []).append(s)
        for fc in sorted(by_fc):
            g = sorted(by_fc[fc], key=lambda s: -s["ifgr"])
            print(f"\n   {fc/1e6:.3f} MHz")
            print("     IFGR  line dB   floor dB  discrim  ADCpk  clip%   "
                  "d(line)/d(-IFGR)")
            prev = None
            for s in g:
                slope = ""
                if prev and s["line_abs_db_mean"] is not None \
                        and prev["line_abs_db_mean"] is not None:
                    dg = prev["ifgr"] - s["ifgr"]
                    if dg:
                        slope = f"{(s['line_abs_db_mean']-prev['line_abs_db_mean'])/dg:+8.3f}"
                print(f"     {s['ifgr']:4.0f}  "
                      f"{(s['line_abs_db_mean'] if s['line_abs_db_mean'] is not None else float('nan')):7.2f}  "
                      f"{(s['floor_db_mean'] if s['floor_db_mean'] is not None else float('nan')):8.2f}  "
                      f"{s['discriminant_db_median']:7.2f}  "
                      f"{(s['adc_peak_max'] or float('nan')):5.3f}  "
                      f"{(s['clip_frac_max'] or 0)*100:5.2f}   {slope}")
                prev = s
        print(f"\n  wrote {a.out}")
    elif summaries:
        print("\n  SUMMARY (conditions: RSPduo, "
              f"{a.rate/1e6:.3f} MS/s, IFGR {a.ifgr} dB, RFGR {a.rfgr}, "
              f"{a.nfft/a.rate*1e3:.0f} ms analysed, {a.comb:.0f} Hz comb, "
              f"config {a.config!r})")
        print("     centre        clock ppm            LO offset Hz        resid  parity")
        for s in summaries:
            sem = f"+-{s['ppm_sem']:.4f}" if s["ppm_sem"] is not None else ""
            lo = (f"{s['lo_err_hz_mean']:+10.1f} +-{s['lo_err_hz_sd']:6.1f}"
                  if s["lo_err_hz_mean"] is not None else "        n/a")
            print(f"   {s['label']:>11}  {s['ppm_mean']:+10.4f} {sem:>9}  {lo}  "
                  f"{s['fit_resid_hz_median']:6.3f}  {','.join(s['parities'])}"
                  f"   (n={s['n_blocks']})")
        print(f"\n  wrote {a.out}")


if __name__ == "__main__":
    main()
