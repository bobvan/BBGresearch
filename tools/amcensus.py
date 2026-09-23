#!/usr/bin/env python3
r"""Absolute, comb-referenced frequency census of the AM broadcast band, through dawn.

Designed by Survey, 2026-09-19, for the X310's BasicRX.  Built here.

WHY THIS BAND ON THIS RECEIVER -- each reason is load-bearing:

  * **The whole band fits in one capture.**  530-1700 kHz spans 1.17 MHz, so every
    carrier is measured SIMULTANEOUSLY against one comb.  The receiver is exactly
    common-mode across all of them, which makes pairwise differentials clean
    rather than approximate.
  * **k = 0.**  At ~1 MHz the comb's sideband artefact
    (`comb-phase-modulation-4400hz`) is identically absent -- it only appears
    above 62.5 MHz.  And BasicRX is LO-FREE, so there is no LO term either.  This
    is the one configuration in which an ABSOLUTE comb-referenced carrier
    frequency can be quoted with nothing hanging over it.
  * **AM is the cold-start rung** of the BBG ladder, and its known limit is
    diurnal: 0.59 m of differential phase scatter in daylight against 3.02 m after
    dark.  This runs THROUGH DAWN, which is the transition that matters, with a
    calibrated receiver.

WHAT IT PRODUCES, in Survey's priority order:
  1. an absolute frequency census -- offset from the 10 kHz raster per carrier,
     comb-referenced.  FCC tolerance is +-20 Hz (2e-5); the interesting result is
     how far inside it transmitters actually sit.
  2. per-carrier availability across a night.
  3. the dawn transition, in amplitude and in pairwise differential scatter.
  4. pairwise differentials, on a band where the receiver cancels exactly.

FOUR TRAPS FROM THE RECORD, each handled here:

  * **TWO peaks are logged per carrier, not one.**  1000 kHz is provably two
    signals 875 Hz apart, and in an earlier AM run **778 of 882 captures landed on
    the wrong one**.  A single peak silently averages two transmitters.
  * **Peak-jumping is FLAGGED, not silently dropped** -- roughly 37% of the band
    was unusable to co-channel interference last time, and a carrier that jumps
    between two peaks must be visible as such.
  * **No phase-slope-after-decimation.**  That estimator tracked AM modulation
    sidebands and was wrong by 2000-35000x.  The SAME log-magnitude zero-padded
    estimator is used for carriers and for comb lines, so any residual bias is
    common-mode and divides out.
  * **COMB LINES MASQUERADE AS CARRIERS.**  Found in the smoke test: the 32 kHz
    comb and the 10 kHz channel raster interleave, so `32 mod 10 = 2` puts a comb
    line within 4 kHz of almost every channel, at 67-70 dB -- far above any real
    station on this antenna.  The first run "tracked" all 118 channels and every
    one was a comb line (1700 kHz offset -3999.88 Hz is the line at 1696000;
    1120 and 1440 kHz are lines exactly).  Peaks on the comb grid are now
    EXCLUDED, using the measured clock ratio so the grid is known to sub-Hz.
    THE COST, and it is unavoidable with a 32 kHz comb: channels at multiples of
    LCM(32, 10) = 160 kHz coincide exactly with comb lines and cannot be measured
    at all -- 640, 800, 960, 1120, 1280, 1440 and 1600 kHz, seven of 118.
  * **A carrier is AM-modulated**, so its amplitude follows programme material.
    Amplitude is a propagation indicator IN AGGREGATE ONLY, never block by block
    (`fm-channel-power-unusable` is the same lesson one band up).

HONEST FRAMING: the antenna is a TV antenna, roughly lambda/300 at 1 MHz.  Every
level here is a FLOOR and nothing in this file characterises the band's field
strength.  What it does characterise -- transmitter frequency and availability --
does not depend on antenna efficiency.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combrun import zp_spectrum, peak_at
from rspclock import analyse, comb_guard
from radiolock import radio
from x310cap import X310

RASTER_HZ = 10000.0          # US AM channel spacing
BAND_LO, BAND_HI = 530e3, 1700e3


COMB_EXCLUDE_HZ = 150.0      # reject a peak this close to a comb line OR its sidebands
SIDEBAND_ORDERS = 4          # the comb's PM sidebands run to at least +-3 in practice

# An AM carrier sits on a 10 kHz multiple to within the FCC's +-20 Hz, so the
# search window only needs to be wide enough for genuinely co-channel signals --
# 1000 kHz is provably two transmitters 875 Hz apart.  +-1500 Hz covers that and
# excludes most comb structure geometrically: comb lines land at 0/2/4/6/8 kHz
# from the raster (32 mod 10 = 2), so only the n-multiple-of-5 lines fall inside.
SEARCH_HALFWIDTH_HZ = 1500.0


def on_comb(f_hz, comb_hz, rr, fm_hz):
    """Is this peak the injected comb, or one of its phase-modulation sidebands?

    MEASURED in the smoke test: excluding only the LINES left the band full of
    peaks at a constant +4416 Hz from every odd line -- f_m exactly.  Those are
    the comb's own PM sidebands (`comb-phase-modulation-4400hz`) and at 43-49 dB
    they still buried everything real.  Exclude the whole family."""
    true_f = f_hz * rr if rr else f_hz
    d = true_f - round(true_f / comb_hz) * comb_hz      # offset from nearest line
    for k in range(-SIDEBAND_ORDERS, SIDEBAND_ORDERS + 1):
        if abs(d - k * fm_hz) < COMB_EXCLUDE_HZ:
            return True
    return False


def peaks_near(P, L, n, fc, rate, target, halfwidth, binhz_zp, ntop=2, minsep=100.0):
    """The strongest `ntop` local maxima within +-halfwidth of `target`.

    TWO peaks, because one silently averages two transmitters sharing a channel.
    Interpolation is the same log-magnitude parabolic fit used for comb lines, so
    estimator bias is common-mode between carrier and reference."""
    M = n * 8
    ctr = M // 2
    lo = int(ctr + (target - halfwidth - fc) / binhz_zp)
    hi = int(ctr + (target + halfwidth - fc) / binhz_zp)
    lo, hi = max(1, lo), min(M - 1, hi)
    if hi - lo < 8:
        return []
    seg = P[lo:hi]
    idx = np.where((seg[1:-1] > seg[:-2]) & (seg[1:-1] > seg[2:]))[0] + 1
    if len(idx) == 0:
        return []
    idx = idx[np.argsort(-seg[idx])]
    out = []
    for i in idx:
        k = lo + int(i)
        f = fc + (k - ctr) * binhz_zp
        if any(abs(f - o["hz"]) < minsep for o in out):
            continue
        a, b, c = float(L[k - 1]), float(L[k]), float(L[k + 1])
        d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0.0
        fhz = fc + (float(k) + d - ctr) * binhz_zp
        w = slice(max(0, k - 4000), min(M, k + 4000))
        snr = 20 * float(np.log10(P[k] + 1e-30)) - 20 * float(np.log10(np.median(P[w]) + 1e-30))
        out.append({"hz": fhz, "snr_db": snr})
        if len(out) >= ntop:
            break
    return out


def null_stamp(comb_hz, block_s, ptp_dev="/dev/ptp0"):
    """Witness (never a gate) for the TIMINCA-null hazard -- see tools/combnull.py.

    A null freezes the PEROUT edge sawtooth into an unknown per-boot bias of up
    to 8 ns and is SILENT: clean residual, healthy discriminant, every gate passes.
    So each record carries where the comb actually sat. Read failure is recorded,
    never fatal.
    """
    try:
        from combnull import read_adj_ppm, null_state
        st = null_state(int(round(1e9 / comb_hz)), read_adj_ppm(ptp_dev),
                        block_s=block_s)
        return {k: st[k] for k in ("adj_ppm", "f_m_hz", "dist_to_null_ppm",
                                   "cycles_per_block", "midpoint_harmonic",
                                   "verdict")}
    except Exception as e:
        return {"verdict": "UNKNOWN", "why_unknown": f"{type(e).__name__}: {e}"}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--subdev", default="Basic")
    ap.add_argument("--antenna", default="B")
    ap.add_argument("--comb", type=float, default=32000.0)
    ap.add_argument("--rate", type=float, default=2e6)
    ap.add_argument("--nfft", type=int, default=1 << 20)
    ap.add_argument("--capture-s", type=float, default=0.6)
    ap.add_argument("--period-s", type=float, default=45.0)
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--fm", type=float, default=4416.0,
                    help="the comb's PM sideband frequency, Hz -- measure it with "
                         "combfold; it tracks the ts2phc correction at 125 Hz/ppm")
    ap.add_argument("--min-snr", type=float, default=15.0,
                    help="log a peak only above this local SNR")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="amcensus.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="AM band comb-referenced census (Survey's design)")
    a = ap.parse_args()

    nsamp = max(a.nfft, int(a.capture_s * a.rate))
    # centre SNAPPED TO A COMB LINE -- tuning half a spacing off makes fit_grid
    # lock onto the midpoints (comb-grid-half-spacing-degeneracy)
    centre = round(((BAND_LO + BAND_HI) / 2) / a.comb) * a.comb
    span_lo, span_hi = centre - 0.45 * a.rate, centre + 0.45 * a.rate
    carriers = [f for f in np.arange(BAND_LO, BAND_HI + 1, RASTER_HZ)
                if span_lo < f < span_hi]
    binhz_zp = a.rate / (a.nfft * 8)
    t_end = time.time() + a.hours * 3600

    print(f"  CONFIG {a.config!r} · comb {a.comb:.0f} Hz · centre {centre/1e3:.0f} kHz "
          f"(snapped to a comb line) · {a.rate/1e6:.2f} MS/s")
    print(f"  band {span_lo/1e3:.0f}-{span_hi/1e3:.0f} kHz covers {len(carriers)} "
          f"raster points of {BAND_LO/1e3:.0f}-{BAND_HI/1e3:.0f} kHz")
    print(f"  {a.nfft/a.rate*1e3:.0f} ms analysed, {binhz_zp:.4f} Hz zero-padded bins, "
          f"one block every {a.period_s:.0f} s until {time.ctime(t_end)}")
    print(f"  antenna is a TV antenna, ~lambda/300 here: every LEVEL is a floor.\n")

    with radio(a.who, a.what, resource=a.addr), open(a.out, "a") as fh:
        r = X310(a.addr, rate=a.rate, freq=centre, gain_reduction=0.0,
                 subdev_match=a.subdev, antenna=a.antenna)
        try:
            n = 0
            while time.time() < t_end:
                t0 = time.time()
                x, rep = r.capture(nsamp)
                if x is None or not rep["clean"]:
                    fh.write(json.dumps({"t": t0, "ok": False,
                                         "why": "capture not clean"}) + "\n")
                    fh.flush()
                    time.sleep(max(0, a.period_s - (time.time() - t0)))
                    continue
                res = analyse(x, r.freq, r.rate, a.nfft, a.comb)
                c = res.get("comb") or {}
                Pz, Lz, nz = zp_spectrum(x[:a.nfft])
                del x
                rec = {"t": t0, "ok": True, "fc": r.freq, "rate": r.rate,
                       "comb_hz": a.comb, "config": a.config,
                       "clock_ppm": c.get("ppm"), "fit_resid_hz": c.get("fit_resid_hz"),
                       "lines_used": c.get("lines_used"),
                       "discriminant_db": c.get("discriminant_db"),
                       "clock_source": r.clock_source, "ref_locked": r.ref_locked}
                rr = 1.0 + (c["ppm"] * 1e-6) if c.get("ppm") is not None else None
                rows = []
                for f0 in carriers:
                    pk = peaks_near(Pz, Lz, nz, r.freq, r.rate, float(f0),
                                    SEARCH_HALFWIDTH_HZ, binhz_zp, ntop=8)
                    n_comb = sum(1 for p in pk if on_comb(p["hz"], a.comb, rr, a.fm))
                    pk = [p for p in pk if p["snr_db"] >= a.min_snr
                          and not on_comb(p["hz"], a.comb, rr, a.fm)]
                    if not pk:
                        continue
                    if rr is None:
                        continue      # no clock ratio -> cannot locate the comb grid
                    row = {"khz": int(round(f0 / 1e3)), "comb_rejected": n_comb}
                    for j, p in enumerate(pk[:2], 1):
                        corr = p["hz"] * rr if rr else None
                        row[f"f{j}"] = round(p["hz"], 3)
                        row[f"a{j}"] = round(p["snr_db"], 2)
                        if corr is not None:
                            o = corr - f0
                            row[f"off{j}"] = round(o, 3)          # Hz from nominal
                            # FCC tolerance is +-20 Hz.  This is a FLAG, not a
                            # filter: a genuinely off-frequency transmitter is a
                            # finding, and hard-gating here would hide it.  But
                            # anything far outside is far more likely to be comb
                            # structure or interference than a station, so the
                            # census should be computed on the flagged subset.
                            row[f"fcc{j}"] = bool(abs(o) <= 20.0)
                    if len(pk) >= 2:
                        row["sep"] = round(abs(pk[0]["hz"] - pk[1]["hz"]), 1)
                    rows.append(row)
                del Pz, Lz
                rec["carriers"] = rows
                rec["comb_null"] = null_stamp(a.comb, a.capture_s)
                fh.write(json.dumps(rec) + "\n"); fh.flush()
                n += 1
                trk = len(rows)
                two = sum(1 for q in rows if "f2" in q)
                infcc = sum(1 for q in rows if q.get("fcc1"))
                rec["n_in_fcc"] = infcc
                print(f"   {time.strftime('%H:%M:%S')}  {trk:3d} peaks, "
                      f"{infcc:3d} within FCC +-20 Hz, {two:3d} second peaks   "
                      + ("clock    n/a" if c.get("ppm") is None
                         else f"clock {c['ppm']:+.4f} ppm")
                      + ("  resid    n/a" if c.get("fit_resid_hz") is None
                         else f"  resid {c['fit_resid_hz']:.4f} Hz"))
                time.sleep(max(0, a.period_s - (time.time() - t0)))
            print(f"\n  {n} blocks written to {a.out}")
        finally:
            r.close()


if __name__ == "__main__":
    main()
