#!/usr/bin/env python3
r"""Pre-registered: does comb+PPS recover a reference we deliberately broke?

Registered BEFORE the measurement in
`docs/measurements/2026-09-18-x310-known-bad-reference-preregistered.md`.  This
script implements that design and nothing else; read the predictions there first.

WHY IT MATTERS.  Every previous demonstration here removed an error we did NOT
control -- a dongle's TCXO drifting on its own, an LO landing where it pleased.  A
referee can call that luck, or selection.  The X310 can be told to run on its
internal TCXO (+1.3539 ppm, measured independently) instead of the external
GNSS-disciplined 10 MHz, so here we SET the error, of known size, and ask whether
comb+PPS returns the same answer either way.  That is a control arm.

THE PREDICTIONS, in the order they discriminate:
  1. uncorrected internal arm shifts by ~+1.35 ppm (~+700 Hz at 518.3 MHz)
  2. the two CORRECTED arms agree to better than 0.05 ppm
  3. THE SHARP ONE -- the comb-derived clock ratio in the internal arm reads
     ~+1.35 ppm relative to the external arm.  1 and 2 could both be satisfied by
     a method that merely regresses everything toward a common answer; 3 requires
     it to report the RIGHT MAGNITUDE for an error established by other means.

THE ARMS ARE INTERLEAVED, NOT SEQUENTIAL.  Standing rule here, earned by an
overnight run split into two halves that left a drift and the treatment
confounded with no way to separate them.  Reference state alternates block by
block, so any drift in the lab, the comb or the transmitter falls on both arms
equally.

THE CORRECTION USES THE DIFFERENCE FORMULATION, so the LO error cancels:
    F_pilot = n_anchor * 32000 + (f_pilot_apparent - f_anchor_apparent) * r
where the anchor is the comb line nearest the pilot and n_anchor its harmonic
number.  A comb line's true frequency is exactly n*32 kHz in PHC time, so this
needs only a coarse r -- it multiplies a ~200 kHz difference rather than a
518 MHz absolute.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combcompress as cc
from combrun import zp_spectrum, peak_at, clock_ratio, COMB_HZ
from radiolock import radio
from x310cap import X310

# ATSC channel 22 occupies 518-524 MHz; the 8VSB pilot sits 309.441 kHz above the
# lower band edge.
CH22_PILOT_HZ = 518_309_441.0
CH22_BAND = (518e6, 524e6)      # the live channel: comb lines inside it are buried

# THE COMB-FITTING WINDOW MUST SIT OUTSIDE THE OCCUPIED CHANNEL.
# MEASURED 2026-09-18: tuned to 518.5 MHz at 2 MS/s -- half the window inside
# ch22 -- 19 of 24 blocks produced a coarse grid with 3200-3630 Hz residual
# against 1055-1092 Hz when it worked, and clock_ratio then built on it and
# returned +30000 to +75000 ppm.  The ATSC payload is a 5.38 MHz noise-like
# carrier whose floor sits far above a comb line, so pick_lines finds a mixture
# of comb and payload and the grid is wrong before the fine fit ever runs.
# Tuning BELOW the channel keeps the pilot in the window and the fitted lines out
# of the payload.


def one_block(r, nfft, nsamp, pilot_hz, anchor_offset_lines=10):
    x, rep = r.capture(nsamp)
    if x is None or not rep["clean"]:
        return {"capture": rep, "ok": False, "why": "capture not clean"}
    fc, rate = r.freq, r.rate
    Xc = np.fft.fftshift(np.fft.fft(np.asarray(x[:nfft], dtype=np.complex128)
                                    * np.hanning(nfft)))
    P = 20 * np.log10(np.abs(Xc) + 1e-20)
    del Xc
    binhz = rate / nfft
    g = cc.fit_grid(P, fc, rate, nfft)
    del P
    if g is None:
        return {"capture": rep, "ok": False, "why": "no comb grid"}
    S, b0, nline, rms = g
    # GATE ON THE COARSE GRID.  A bad grid does not announce itself downstream --
    # it produces a confident, precise, wrong clock ratio.
    if not cc.fit_ok({"spacing_hz": S * binhz, "resid_hz": rms * binhz,
                      "n_lines": nline}):
        return {"capture": rep, "ok": False,
                "why": f"coarse grid rejected: {nline} lines, "
                       f"resid {rms*binhz:.1f} Hz",
                "grid_resid_hz": rms * binhz, "n_lines": int(nline)}
    Pz, Lz, nz = zp_spectrum(x[:nfft])
    del x
    cr = clock_ratio(Pz, Lz, nz, fc, rate, S, b0, binhz)
    pilot = peak_at(Pz, Lz, nz, fc, rate, pilot_hz, 5e3)
    # ANCHOR: a comb line measured with the SAME estimator in the SAME spectrum,
    # so the LO error is common-mode and divides out.  Deliberately NOT the
    # nearest line: the ch22 pilot is 5.4 kHz from its nearest comb line and
    # ~27 dB stronger, so the nearest-line search window can be won by the pilot
    # itself -- MEASURED, four blocks where anchor SNR equalled pilot SNR exactly
    # and the difference formulation silently evaluated pilot minus pilot.
    # Standing off by a few lines costs nothing: r good to 1 ppm over a 320 kHz
    # difference leaves 0.3 Hz, against 518 MHz of leverage if we used absolutes.
    k_near = round((pilot_hz - (fc + b0 * binhz)) / (S * binhz))
    k_anchor = k_near - int(anchor_offset_lines)
    f_anchor_pred = fc + (b0 + k_anchor * S) * binhz
    anchor = peak_at(Pz, Lz, nz, fc, rate, f_anchor_pred, 0.10 * COMB_HZ)
    del Pz, Lz
    out = {"capture": rep, "ok": bool(cr and pilot and anchor),
           "n_lines": int(nline), "grid_resid_hz": rms * binhz}
    if cr:
        out.update({"r": cr["r"], "ppm": (cr["r"] - 1) * 1e6,
                    "lo_err_hz": cr["lo_err_hz"], "fit_resid_hz": cr["fit_resid_hz"],
                    "lines_used": cr["n_used"], "parity": cr["parity"]})
    if pilot:
        out["pilot_apparent_hz"] = pilot["hz"]
        out["pilot_snr_db"] = pilot["snr_db"]
    if anchor and pilot and abs(anchor["hz"] - pilot["hz"]) < 0.5 * COMB_HZ:
        # the anchor search landed on (or beside) the pilot -- refuse the block
        return {"capture": rep, "ok": False,
                "why": f"anchor {anchor['hz']:.1f} Hz is within half a comb "
                       f"spacing of the pilot -- not a comb line",
                "anchor_snr_db": anchor["snr_db"],
                "pilot_snr_db": pilot["snr_db"]}
    if anchor and cr:
        n_anchor = round(anchor["hz"] * cr["r"] / COMB_HZ)
        out["anchor_apparent_hz"] = anchor["hz"]
        out["anchor_n"] = int(n_anchor)
        out["anchor_snr_db"] = anchor["snr_db"]
        if pilot:
            out["pilot_corrected_hz"] = (n_anchor * COMB_HZ
                                         + (pilot["hz"] - anchor["hz"]) * cr["r"])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--rate", type=float, default=4e6)
    ap.add_argument("--freq", type=float, default=516.5e6,
                    help="tuned BELOW ch22 so the fitted comb lines sit outside "
                         "the occupied channel while the pilot stays in window")
    ap.add_argument("--anchor-offset-lines", type=int, default=10)
    ap.add_argument("--pilot", type=float, default=CH22_PILOT_HZ)
    ap.add_argument("--gain-reduction", type=float, default=6.0)
    ap.add_argument("--nfft", type=int, default=1 << 21)
    ap.add_argument("--capture-s", type=float, default=0.6)
    ap.add_argument("--pairs", type=int, default=8,
                    help="external/internal PAIRS; the arms alternate every block")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="x310ref.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="X310 known-bad-reference test (pre-registered)")
    a = ap.parse_args()

    nsamp = max(a.nfft, int(a.capture_s * a.rate))
    print(f"  CONFIG DECLARED: {a.config!r} -- unverifiable by this script.")
    print(f"  {a.freq/1e6:.3f} MHz, {a.rate/1e6:.3f} MS/s, "
          f"{a.nfft/a.rate*1e3:.0f} ms analysed, pilot {a.pilot/1e6:.6f} MHz")
    print(f"  {a.pairs} interleaved pairs (arms alternate EVERY block)\n")

    rows = []
    with radio(a.who, a.what, resource=a.addr), open(a.out, "a") as fh:
        r = X310(a.addr, rate=a.rate, freq=a.freq,
                 gain_reduction=a.gain_reduction)
        try:
            print("   arm        ref_locked  clock ppm    LO err Hz   "
                  "pilot apparent Hz   pilot corrected Hz   resid")
            for i in range(a.pairs):
                for arm in ("external", "internal"):
                    cs, ts, rl = r.set_reference(arm)
                    res = one_block(r, a.nfft, nsamp, a.pilot,
                                    a.anchor_offset_lines)
                    res.update({"t": time.time(), "pair": i, "arm": arm,
                                "clock_source": cs, "time_source": ts,
                                "ref_locked": rl, "config": a.config,
                                "conditions": r.conditions()})
                    rows.append(res)
                    fh.write(json.dumps(res) + "\n"); fh.flush()
                    if not res["ok"]:
                        print(f"   {arm:9s}  {rl:5s}       -- {res.get('why')}")
                        continue
                    print(f"   {arm:9s}  {rl:5s}   {res['ppm']:+9.4f}  "
                          f"{res['lo_err_hz']:+11.1f}  {res['pilot_apparent_hz']:18.4f}  "
                          f"{res.get('pilot_corrected_hz', float('nan')):18.4f}  "
                          f"{res['fit_resid_hz']:6.3f}")
        finally:
            r.set_reference("external")
            r.close()

    # ---- the three predictions, judged
    def arm(name, key):
        return np.array([x[key] for x in rows
                         if x.get("ok") and x["arm"] == name and key in x])
    ext_ppm, int_ppm = arm("external", "ppm"), arm("internal", "ppm")
    ext_u, int_u = arm("external", "pilot_apparent_hz"), arm("internal", "pilot_apparent_hz")
    ext_c, int_c = arm("external", "pilot_corrected_hz"), arm("internal", "pilot_corrected_hz")
    if not (len(ext_u) and len(int_u)):
        print("\n  too few usable blocks to judge")
        return
    print(f"\n  RESULT  (n = {len(ext_u)} external, {len(int_u)} internal blocks)")
    du = int_u.mean() - ext_u.mean()
    print(f"\n  [1] UNCORRECTED pilot, internal - external: {du:+.2f} Hz "
          f"= {du/a.pilot*1e6:+.4f} ppm     (predicted ~ +1.35 ppm, ~ +700 Hz)")
    if len(ext_c) and len(int_c):
        dc = int_c.mean() - ext_c.mean()
        print(f"  [2] CORRECTED   pilot, internal - external: {dc:+.4f} Hz "
              f"= {dc/a.pilot*1e6:+.6f} ppm   (predicted better than 0.05 ppm)")
        print(f"      improvement factor: {abs(du/dc):,.0f}x" if dc else "")
    dr = int_ppm.mean() - ext_ppm.mean()
    print(f"  [3] COMB-DERIVED clock ratio, internal - external: {dr:+.4f} ppm "
          f"(sd {np.hypot(int_ppm.std(), ext_ppm.std()):.4f})")
    print(f"      predicted ~ +1.35 ppm -- THE SHARP TEST: the method must report")
    print(f"      the right MAGNITUDE for an error established by other means.")
    print(f"\n  wrote {a.out}")


if __name__ == "__main__":
    main()
