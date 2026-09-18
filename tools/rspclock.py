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


def analyse(x, fc, rate, nfft):
    """One block -> grid fit + two-parameter clock/LO fit.  Same path as combrun."""
    if len(x) < nfft:
        return {"error": f"block too short: {len(x)} < {nfft}"}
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
    out = {"floor_db": float(np.median(P)), "binhz": binhz}

    g = cc.fit_grid(P, fc, rate, nfft)
    if g is None:
        out["comb"] = None
        out["why"] = "no grid found"
        return out
    S, b0, nline, rms = g
    sp = S * binhz
    on, mid, non, nmid, _ = cc.on_and_mid(P, nfft, S, b0)
    del P
    Pz, Lz, nz = zp_spectrum(x[:nfft])
    cr = clock_ratio(Pz, Lz, nz, fc, rate, S, b0, binhz)
    del Pz, Lz
    out["comb"] = {
        "spacing_hz": sp, "resid_hz": rms * binhz, "n_lines": nline,
        "on_db": on, "mid_db": mid,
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
    ap.add_argument("--ifgr", type=float, default=40.0,
                    help="IF gain REDUCTION in dB (larger = less signal). "
                         "40 is well clear of the compressed IFGR-20 anchor.")
    ap.add_argument("--rfgr", type=float, default=0.0)
    ap.add_argument("--blocks", type=int, default=5)
    ap.add_argument("--nfft", type=int, default=1 << 20)
    ap.add_argument("--capture-s", type=float, default=2.2,
                    help="capture length; >=2 s so the wall-clock loss check has power")
    ap.add_argument("--out", default="rspclock.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="RSPduo clock ratio and LO offset vs the comb")
    a = ap.parse_args()

    freqs = [float(v) for v in a.freqs.split(",")]
    nsamp = max(a.nfft, int(a.capture_s * a.rate))

    print(f"  comb {COMB_HZ:.0f} Hz · rate {a.rate/1e6:.3f} MS/s · nfft {a.nfft} "
          f"({a.nfft/a.rate*1e3:.0f} ms analysed of {nsamp/a.rate*1e3:.0f} ms captured)")
    print(f"  IFGR {a.ifgr} dB (a REDUCTION), RFGR {a.rfgr}")

    summaries = []
    with radio(a.who, a.what, resource=a.devargs), open(a.out, "a") as fh:
        for fc_req in freqs:
            r = Rsp(a.devargs, rate=a.rate, freq=fc_req, bandwidth=a.bandwidth,
                    antenna=a.antenna, ifgr=a.ifgr, rfgr=a.rfgr)
            try:
                cond = r.conditions()
                fc = r.freq          # what the tuner reports, not what we asked
                print(f"\n  == {fc/1e6:.3f} MHz (requested {fc_req/1e6:.3f}) · "
                      f"bw {r.bandwidth/1e6:.3f} MHz · {r.antenna} ==")
                rows = []
                for i in range(a.blocks):
                    x, rep = r.capture(nsamp)
                    if x is None or not rep["clean"]:
                        print(f"   blk {i}: CAPTURE NOT CLEAN -- excluded  "
                              f"{ {k: rep[k] for k in ('received','overflows','timeouts','rate_check')} }")
                        fh.write(json.dumps({"t": time.time(), "fc": fc,
                                             "conditions": cond, "capture": rep,
                                             "excluded": True}) + "\n")
                        continue
                    res = analyse(x, fc, r.rate, a.nfft)
                    del x
                    rows.append(res)
                    fh.write(json.dumps({"t": time.time(), "fc": fc,
                                         "conditions": cond, "capture": rep,
                                         "analysis": res}) + "\n")
                    fh.flush()
                    c = res.get("comb")
                    if not c:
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
                s = summarise(rows, f"{fc/1e6:.3f} MHz")
                if s:
                    summaries.append(s)
                    fh.write(json.dumps({"t": time.time(), "summary": s}) + "\n")
            finally:
                r.close()

    if summaries:
        print("\n  SUMMARY (conditions: RSPduo, "
              f"{a.rate/1e6:.3f} MS/s, IFGR {a.ifgr} dB, RFGR {a.rfgr}, "
              f"{a.nfft/a.rate*1e3:.0f} ms analysed, {COMB_HZ:.0f} Hz comb)")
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
