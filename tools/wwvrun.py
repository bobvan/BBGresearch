#!/usr/bin/env python3
r"""Overnight comb-calibrated measurement of WWV against its caesium reference.

WHAT THIS DOES AND DOES NOT DEMONSTRATE -- read before quoting a number.
On the X310 the receiver clock is ALREADY GNSS-disciplined, so the uncorrected
error is already at the ppb level and there is essentially nothing for the comb to
remove.  MEASURED 2026-09-18: uncorrected -5.36, +0.81, -1.52 ppb at 10, 15 and
20 MHz.  So this run measures the **floor of the method** -- how closely a
comb-calibrated chain agrees with caesium when the receiver is good -- and it does
NOT reproduce the abstract's +3.6 ppm -> +0.12 ppb demonstration, which needed a
receiver with a real error.  That demonstration needs the dongle, and an antenna
with some gain at 10 MHz.

WHY THIS INSTRUMENT.  The external-truth figure in the PTTI abstract (+0.12 ppb
against +3.6 ppm uncorrected) was taken on an RTL-SDR.  The X310's BasicRX is a
strictly better instrument for it and was not available then:

  * **LO-free** -- no mixer, no synthesiser, so the intercept cannot hide a
    tuning error and the two-parameter fit degenerates to slope alone.
  * **GNSS-disciplined clock**, asserted per block, not assumed.
  * **Hardware timestamps**, so loss is detected exactly rather than inferred.
  * **k = 0 below 62.5 MHz**, so the comb's own sideband artefact
    (`comb-phase-modulation-4400hz`) is identically absent at every WWV
    frequency.  This is the band where absolute comb-referenced numbers are safe,
    and the only band where they are.

WHAT IT MEASURES.  Per block: fit the comb to get the sample-clock ratio, measure
the WWV carrier, and report the carrier corrected by that ratio against its
nominal.  WWV is caesium-referenced and owes nothing to this laboratory, so the
residual is an end-to-end error of the whole chain.

NIGHT PROPAGATION is why this runs unattended, and why NO FREQUENCY IS EVER
DROPPED.  Which bands are open changes completely across a night: 2.5 and 5 MHz
open after midnight as D-layer absorption goes, while 20 MHz fades as the MUF
falls.  Judging a frequency on early-evening reception and removing it is how you
miss the hours it was there for -- the per-block gates cost nothing on a dead
band, and a frequency that is not being scanned cannot come back.

The antenna is a TV antenna with no HF resonance, so poor reception bounds what
the technique does on an unsuitable antenna rather than characterising the
frequency.  A better HF antenna is expected before submission.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combrun import zp_spectrum, peak_at
from rspclock import analyse
from radiolock import radio
from x310cap import X310

MIN_CARRIER_SNR_DB = 25.0    # below this the argmax is noise, not the carrier

# A SECOND gate, because SNR alone is not enough.  MEASURED 2026-09-18: a 15 MHz
# block scraped past at 25.2 dB and returned +6114 ppb -- 6.1 ppm, which a
# caesium-referenced transmitter cannot be.  On a GNSS-disciplined receiver the
# UNCORRECTED error cannot plausibly exceed ~1 ppm either, so anything beyond
# that is a wrong peak and not a measurement.  RAISE THIS for a free-running
# receiver, where a genuine ppm-scale clock error is exactly what we are there
# to measure.
MAX_PLAUSIBLE_PPM = 1.0

# A THIRD gate, and the one this tool shipped without.  A negative discriminant
# means the grid landed on the MIDPOINTS between comb lines, so the "clock ratio"
# derived from it is a fit to empty spectrum.  MEASURED overnight 2026-09-18:
# 100% of 10 MHz blocks came back at -21 to -29 dB and every clock ratio from
# them was meaningless, while 50% of 20 MHz blocks were below 6 dB and diluted
# the result 2:1.  Gating on it turned "the correction makes things worse" into
# "the correction improves the median 48-fold".  It costs blocks and buys truth.
# GATE ON THE FIT RESIDUAL, NOT PRIMARILY ON THE DISCRIMINANT.
# MEASURED overnight 2026-09-18/19 on 1020 usable blocks, separating the broken
# 10 MHz population from the sound 15/20 MHz one:
#     residual      broken p10 0.0044 Hz   vs   sound p90 0.0006 Hz   -- 7x gap
#     discriminant  broken p90 -22.3 dB    vs   sound p10   +5.1 dB   -- sign only
# Both separate cleanly, but the residual separates by a factor and the
# discriminant only by a sign -- and a 6 dB discriminant gate ALSO rejected half
# the 20 MHz blocks, whose comb is weak (1/f envelope) but whose fits were sound
# at 0.0004 Hz.  That threw away 274 good blocks on the one frequency with a
# 74 dB carrier.
MAX_FIT_RESID_HZ = 0.002

# The residual is computed AFTER robust trimming, so in principle a fit could
# make it small by discarding evidence.  CHECKED on the same data and it did not
# happen -- broken fits used a median of 20 lines against 21 for sound ones -- but
# the mechanism is real, so the residual is paired with a floor on lines kept.
MIN_LINES_USED = 12

# Kept as a cheap secondary, at a threshold low enough not to reject a weak but
# sound comb.  A midpoint lock is strongly NEGATIVE (-22 dB and below), so this
# catches it without touching the 5-6 dB fits the old 6 dB gate was discarding.
MIN_DISCRIMINANT_DB = 0.0

# TUNE TO A COMB LINE, NEVER TO THE CARRIER.
# `fit_grid` references the grid phase to BAND CENTRE.  When the centre sits
# exactly HALF a comb spacing from a line the phase is degenerate and the fit
# locks onto the MIDPOINTS -- a negative discriminant and a clock ratio fitted to
# empty spectrum.  MEASURED 2026-09-19, and it follows the fractional offset and
# not the frequency:
#     10.0000 MHz (0.500 of a spacing)  discriminant -24.4 dB, 0 lines   FAILS
#     10.0040 MHz (0.625)                            +23.4 dB, 63 lines
#     10.0160 MHz (0.000)                            +21.7 dB, 63 lines
#     20.0000 MHz (0.000)                             +5.6 dB, 63 lines
#     20.0160 MHz (0.500)                             +0.5 dB, 0 lines   FAILS
# WWV sits at exactly 312.5 spacings at 10 MHz, so an overnight run tuned to the
# carrier lost every one of its 407 ten-megahertz blocks to this.
# Tuning to the nearest comb LINE costs nothing -- the carrier is at most half a
# spacing away and stays well inside the passband.
def tune_for(carrier_hz, comb_hz):
    return round(float(carrier_hz) / float(comb_hz)) * float(comb_hz)

WWV = {2.5e6: "WWV 2.5 MHz", 5e6: "WWV 5 MHz", 10e6: "WWV 10 MHz",
       15e6: "WWV 15 MHz", 20e6: "WWV 20 MHz"}


def one(r, carrier_hz, nfft, nsamp, comb_hz, search_hz, max_ppm):
    """Return the carrier corrected by the comb-derived clock ratio."""
    x, rep = r.capture(nsamp)
    if x is None or not rep["clean"]:
        return {"ok": False, "why": "capture not clean", "capture": rep}
    res = analyse(x, r.freq, r.rate, nfft, comb_hz)
    c = res.get("comb")
    if not c or c.get("r_clock") is None and c.get("ppm") is None:
        del x
        return {"ok": False, "why": res.get("why", "no comb fit"),
                "capture": rep}
    Pz, Lz, nz = zp_spectrum(x[:nfft])
    del x
    pk = peak_at(Pz, Lz, nz, r.freq, r.rate, carrier_hz, search_hz)
    del Pz, Lz
    if pk is None:
        return {"ok": False, "why": "carrier not found", "comb": c,
                "capture": rep}
    # A weak "carrier" in a +-200 Hz window is whatever noise won the argmax, not
    # WWV.  MEASURED: 2.5 and 5 MHz on a TV antenna returned -8935, -40049 and
    # -19972 ppb -- tens of ppm, which a caesium-referenced transmitter cannot do.
    # Those are wrong peaks and must be refused, not averaged in.
    if pk["snr_db"] < MIN_CARRIER_SNR_DB:
        return {"ok": False, "why": f"carrier only {pk['snr_db']:.1f} dB -- "
                                    f"below {MIN_CARRIER_SNR_DB} dB, not WWV",
                "carrier_snr_db": pk["snr_db"], "capture": rep}
    off_ppm = (pk["hz"] / carrier_hz - 1) * 1e6
    if abs(off_ppm) > max_ppm:
        return {"ok": False,
                "why": f"carrier {off_ppm:+.2f} ppm from nominal at "
                       f"{pk['snr_db']:.1f} dB -- implausible for a caesium "
                       f"reference, so this is a wrong peak",
                "carrier_snr_db": pk["snr_db"], "off_ppm": off_ppm,
                "capture": rep}
    d = c.get("discriminant_db")
    fr = c.get("fit_resid_hz")
    lu = c.get("lines_used") or 0
    if fr is None or fr > MAX_FIT_RESID_HZ:
        return {"ok": False,
                "why": f"comb fit residual {fr} Hz exceeds {MAX_FIT_RESID_HZ} -- "
                       f"the fitted lines are not collinear, so the clock ratio "
                       f"is not a measurement of one comb",
                "fit_resid_hz": fr, "discriminant_db": d,
                "carrier_snr_db": pk["snr_db"], "capture": rep}
    if lu < MIN_LINES_USED:
        return {"ok": False,
                "why": f"only {lu} lines survived trimming (need "
                       f"{MIN_LINES_USED}) -- a small residual on few lines is "
                       f"collinearity by selection, not by measurement",
                "lines_used": lu, "fit_resid_hz": fr,
                "carrier_snr_db": pk["snr_db"], "capture": rep}
    if d is None or d < MIN_DISCRIMINANT_DB:
        return {"ok": False,
                "why": f"comb discriminant {d} dB -- negative means the grid is "
                       f"on the MIDPOINTS and its clock ratio fits empty spectrum",
                "discriminant_db": d, "fit_resid_hz": fr,
                "carrier_snr_db": pk["snr_db"], "capture": rep}
    rr = 1.0 + (c["ppm"] * 1e-6)
    corrected = pk["hz"] * rr
    return {"ok": True, "capture_clean": rep["clean"],
            "carrier_apparent_hz": pk["hz"], "carrier_snr_db": pk["snr_db"],
            "r_clock": rr, "ppm": c["ppm"],
            "carrier_corrected_hz": corrected,
            "err_uncorrected_hz": pk["hz"] - carrier_hz,
            "err_corrected_hz": corrected - carrier_hz,
            "err_uncorrected_ppb": (pk["hz"] / carrier_hz - 1) * 1e9,
            "err_corrected_ppb": (corrected / carrier_hz - 1) * 1e9,
            "lo_err_hz": c.get("lo_err_hz"), "fit_resid_hz": c.get("fit_resid_hz"),
            "discriminant_db": c.get("discriminant_db"),
            "lines_used": c.get("lines_used")}


def null_stamp(comb_hz, block_s, ptp_dev="/dev/ptp0"):
    """Stamp every record with where the comb sits relative to a TIMINCA null.

    A null freezes the PEROUT edge-placement sawtooth into an unknown per-boot
    bias of up to 8 ns, and it is SILENT -- clean residual, healthy discriminant,
    every gate passes. So record the state with each capture rather than trusting
    that it was fine. Failure to read is recorded, never fatal: this is a witness,
    not a gate. See tools/combnull.py.
    """
    try:
        from combnull import read_adj_ppm, null_state
        adj = read_adj_ppm(ptp_dev)
        s = null_state(int(round(1e9 / comb_hz)), adj, block_s=block_s)
        return {k: s[k] for k in ("adj_ppm", "f_m_hz", "dist_to_null_ppm",
                                  "cycles_per_block", "midpoint_harmonic",
                                  "verdict")}
    except Exception as e:
        return {"verdict": "UNKNOWN", "why_unknown": f"{type(e).__name__}: {e}"}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--radio", default="x310", choices=["x310", "rtl"])
    ap.add_argument("--index", type=int, default=0, help="rtl device index")
    ap.add_argument("--device", default="rtl-BBG0", help="rtl lock name")
    ap.add_argument("--gain", type=float, default=40.2, help="rtl tuner gain dB")
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--subdev", default="Basic")
    ap.add_argument("--antenna", default="B")
    ap.add_argument("--comb", type=float, default=32000.0)
    ap.add_argument("--rate", type=float, default=2e6)
    ap.add_argument("--nfft", type=int, default=1 << 21)
    ap.add_argument("--capture-s", type=float, default=1.2)
    ap.add_argument("--search-hz", type=float, default=200.0)
    ap.add_argument("--min-snr", type=float, default=10.0)
    ap.add_argument("--hours", type=float, default=9.0)
    ap.add_argument("--freqs", default="2.5e6,5e6,10e6,15e6,20e6",
                    help="ALL FIVE, always. An earlier version dropped 2.5 and "
                         "5 MHz because they were dead in the early evening -- "
                         "which is exactly backwards: those are the frequencies "
                         "that come alive after midnight as D-layer absorption "
                         "goes, while 20 MHz fades as the MUF drops. The gates "
                         "reject a dead band per block at no cost; a dropped "
                         "frequency cannot come back.")
    ap.add_argument("--max-ppm", type=float, default=MAX_PLAUSIBLE_PPM,
                    help="reject a 'carrier' further than this from nominal; "
                         "raise it for a free-running receiver")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="wwvrun.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="overnight comb-calibrated WWV vs caesium")
    a = ap.parse_args()

    nsamp = max(a.nfft, int(a.capture_s * a.rate))
    freqs = [float(v) for v in a.freqs.split(",")]
    if a.radio == "rtl":
        for f in freqs:
            if f > 14.4e6:
                raise SystemExit(f"{f/1e6} MHz is above the dongle's 14.4 MHz "
                                 "direct-sampling Nyquist and would alias")
    for f in freqs:
        if f >= 62.5e6:
            raise SystemExit(f"{f/1e6} MHz is above 62.5 MHz -- k != 0 and the "
                             "comb artefact would contaminate an absolute number")
    t_end = time.time() + a.hours * 3600
    print(f"  CONFIG {a.config!r} · comb {a.comb:.0f} Hz · {a.rate/1e6:.1f} MS/s · "
          f"{a.nfft/a.rate*1e3:.0f} ms analysed · until {time.ctime(t_end)}")
    print("  all frequencies below 62.5 MHz: k = 0, comb sideband artefact absent\n")

    lockkw = {"resource": a.addr} if a.radio == "x310" else {"device": a.device}
    with radio(a.who, a.what, **lockkw), open(a.out, "a") as fh:
        if a.radio == "x310":
            r = X310(a.addr, rate=a.rate, freq=freqs[0], gain_reduction=0.0,
                     subdev_match=a.subdev, antenna=a.antenna)
        else:
            # DIRECT SAMPLING (Q branch): the dongle bypasses its tuner and the
            # RTL2832 downconverts from its own 28.8 MHz ADC, so HF is genuine
            # rather than aliased -- but only below 14.4 MHz.  15 and 20 MHz
            # would fold and are refused above.
            from rtlbands import RtlAdapter, tuner_steps
            r = RtlAdapter(a.index, a.rate, tune_for(freqs[0], a.comb),
                           tuner_steps(a.index), direct=2)
            r.set_ifgr(r.gmax - a.gain)
        try:
            n = 0
            while time.time() < t_end:
                for fc in freqs:
                    if time.time() >= t_end:
                        break
                    try:
                        r.set_freq_checked(tune_for(fc, a.comb), tol_hz=1e3)
                    except Exception as e:
                        print(f"   {fc/1e6:6.2f} retune failed: {e}")
                        continue
                    rec = one(r, fc, a.nfft, nsamp, a.comb, a.search_hz, a.max_ppm)
                    rec.update({"t": time.time(), "fc": r.freq,
                                "radio": a.radio,
                                "label": WWV.get(fc, f"{fc/1e6} MHz"),
                                "comb_hz": a.comb, "config": a.config,
                                "clock_source": getattr(r, "clock_source", None),
                                "ref_locked": getattr(r, "ref_locked", None),
                                "comb_null": null_stamp(a.comb, a.capture_s)})
                    fh.write(json.dumps(rec) + "\n"); fh.flush()
                    n += 1
                    if not rec["ok"]:
                        print(f"   {time.strftime('%H:%M')} {fc/1e6:6.2f} MHz  "
                              f"-- {rec.get('why')}")
                    elif rec["carrier_snr_db"] < a.min_snr:
                        print(f"   {time.strftime('%H:%M')} {fc/1e6:6.2f} MHz  "
                              f"carrier only {rec['carrier_snr_db']:.1f} dB "
                              f"-- below {a.min_snr:.0f} dB, not trusted")
                    else:
                        print(f"   {time.strftime('%H:%M')} {fc/1e6:6.2f} MHz  "
                              f"SNR {rec['carrier_snr_db']:5.1f} dB   "
                              f"uncorrected {rec['err_uncorrected_ppb']:+10.2f} ppb   "
                              f"corrected {rec['err_corrected_ppb']:+8.3f} ppb   "
                              f"resid {rec['fit_resid_hz']:.4f} Hz")
            print(f"\n  {n} blocks written to {a.out}")
        finally:
            r.close()


if __name__ == "__main__":
    main()
