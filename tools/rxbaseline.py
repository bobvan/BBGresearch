#!/usr/bin/env python3
"""Phase 1 of the formal calibration: catalogue a receiver's OWN spectrum into a terminator.

WHY THIS IS FIRST.  Every later phase attributes features to the watermark, and it can only do
that against a baseline of what the receiver produces with NOTHING connected.  The +2247 Hz and
+-549 Hz sidebands argued over on 2026-09-24 had no such baseline, which is why they could only
be guessed at.  A feature that coincides with one catalogued here is the receiver; one that does
not is the input.

RATE IS HARD-CAPPED AT 12.5 MS/s, AND THE REASON IS NOT PACKET LOSS.  MadHat's macb driver
kills the link above it (25 MS/s in ~3 min, `madhat-nic-rate-limit`), and the DOCUMENTED
RECOVERY IS AN `ip link` BOUNCE -- which silently kills ts2phc for every agent on the bench.
So the failure path forces the one prohibited action, and the cap is a safety rule rather than
a throughput preference.  The band is covered by TILING tuned captures instead.  Nothing is
lost to aliasing by doing so: the X310's DDC decimation filters anti-alias everything the
board's analogue LPF passes, and the LPF's own job -- suppressing content between its corner
and the 100 MHz ADC Nyquist -- is unaffected by the output rate.

THE DETECTION THRESHOLD KNOWS HOW MANY BINS IT SEARCHED.  A full-band scan examines ~2e6 bins
per tile, and the maximum of that many exponential bins already sits ~13.4 dB above their
median (H_m/ln2).  A "10 dB above the floor" gate would therefore fire on pure noise across a
whole tile.  The default margin is 20 dB and the expected noise maximum is printed beside it,
so a reader can see the level at which a catalogue of nothing would start reporting features.

LEVELS ARE ABSOLUTE (dBFS), NOT OVER A LOCAL FLOOR.  The floor moves between tiles and with
gain, so an over-floor figure cannot be compared across them -- which is exactly why the
over-floor framing could not decide whether a feature was injected or internal.
"""
import argparse, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

RATE_CAP = 12.5e6          # see the module docstring: this is a ts2phc safety rule


def features(x, rate, centre_hz, margin_db=20.0, guard_bins=4, nfft=None,
             dc_guard_hz=20e3, usable_frac=0.40, cap=200):
    """Absolute-level features above (median + margin). Returns (rows, meta)."""
    n = nfft or (1 << int(np.floor(np.log2(x.size))))
    X = np.fft.fft(x[:n] * np.hanning(n))
    # normalise so a full-scale complex tone reads 0 dBFS through a Hann window
    P = (X.real.astype(np.float64) ** 2 + X.imag.astype(np.float64) ** 2) / (n * 0.5) ** 2
    binhz = rate / n
    med = float(np.median(P))
    thr = med * 10 ** (margin_db / 10.0)
    H = sum(1.0 / i for i in range(1, n + 1))
    noise_max_db = 10 * np.log10(H / np.log(2.0))

    # TWO EXCLUSIONS, both learned from this tool's own first run on a terminator.
    #
    # DC: the DDC's DC spike has a broad skirt, and cataloguing it feature-by-feature filled
    # 176 of the first run's rows and SATURATED the 200-feature cap on the lowest tile -- so
    # that tile came back incomplete while looking merely busy.  DC is a known artefact, so it
    # is reported ONCE as its own row rather than as hundreds.
    #
    # BAND EDGE: a 12.5 MS/s tile's DDC passband is not +-6.25 MHz.  The first run accepted a
    # feature at 0.48x the rate, deep in the decimation filter's rolloff, where the recorded
    # LEVEL is attenuated by an unrecorded amount -- a level that cannot be compared with the
    # same feature seen mid-band in the neighbouring tile.  Accept only the flat region and
    # let the tiles' overlap cover the rest.
    dc_db = float(10 * np.log10(
        P[(np.arange(-int(dc_guard_hz / binhz), int(dc_guard_hz / binhz) + 1)) % n].max()))
    lim = usable_frac * rate

    idx = np.flatnonzero(P > thr)
    rows, used = [], []
    for i in sorted(idx, key=lambda j: -P[j]):
        f_bb = (i if i < n // 2 else i - n) * binhz
        if abs(f_bb) <= dc_guard_hz:
            continue                          # DC, reported separately
        if abs(f_bb) > lim:
            continue                          # in the decimation rolloff; level not comparable
        if any(abs(f_bb - u) < guard_bins * binhz for u in used):
            continue
        used.append(f_bb)
        # A REAL-INPUT BOARD GIVES A HERMITIAN SPECTRUM, so every feature appears mirrored
        # and a NEGATIVE absolute frequency is the image of its positive twin, not a second
        # feature.  Observed on the LFRX single-ended: +-0.5995, +-0.0464, +-0.0084 MHz all
        # came back as pairs.  Flagged rather than dropped, because on a complex-IF board the
        # same row would be a genuine distinct feature.
        f_abs = centre_hz + f_bb
        rows.append({"f_abs_hz": f_abs, "f_bb_hz": f_bb,
                     "hermitian_image": bool(f_abs < 0),
                     "dbfs": float(10 * np.log10(P[i])),
                     "db_over_floor": float(10 * np.log10(P[i] / med))})
        if len(rows) >= cap:
            break
    meta = {"nfft": n, "binhz": binhz, "floor_dbfs_per_bin": float(10 * np.log10(med)),
            "margin_db": margin_db, "noise_max_db": float(noise_max_db),
            "bins_searched": n, "centre_hz": centre_hz,
            "dc_spike_dbfs": dc_db, "dc_guard_hz": dc_guard_hz,
            "usable_span_hz": 2 * lim, "cap": cap, "capped": len(rows) >= cap}
    return rows, meta


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--subdev", default="LF", help="subdev match; LF selects the LFRX")
    ap.add_argument("--antenna", default="A")
    ap.add_argument("--rate", type=float, default=6.25e6,
                    help="default 6.25 MS/s since 2026-10-06: at 12.5 the X310 stream delayed bbgld's EXTINT samples on MadHat (1-2 s late) and overflowed; 12.5 stays the hard cap")
    ap.add_argument("--centres", default="6,12,18,24,30", help="MHz, comma separated")
    ap.add_argument("--secs", type=float, default=0.5)
    ap.add_argument("--margin", type=float, default=20.0, help="dB above the median floor")
    ap.add_argument("--dc-guard", type=float, default=20e3,
                    help="Hz around DC excluded from the catalogue and reported once instead")
    ap.add_argument("--usable-frac", type=float, default=0.40,
                    help="accept features only within this fraction of the rate either side "
                         "of centre; beyond it the decimation filter attenuates by an "
                         "unrecorded amount and the level is not comparable between tiles")
    ap.add_argument("--gains", default=None,
                    help="comma-separated gains to repeat at, e.g. '6,0'. A feature that "
                         "scales with the gain step enters AT OR BEFORE the gain stage; one "
                         "that does not is generated after it. Do NOT read 'scales' as "
                         "'external' -- on a TERMINATED input there is no outside, so it "
                         "means the feature couples into the front end rather than being "
                         "made in the ADC/DDC. NOTE this is a RECEIVER-gain sweep, "
                         "legitimate here because the receiver's own spectrum IS the "
                         "subject; from Phase 2 on, vary level at the SOURCE.")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="Phase 1 terminator baseline")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()          # -h returns here, before ANY hardware is touched

    if a.rate > RATE_CAP:
        raise SystemExit(
            f"refusing {a.rate/1e6:g} MS/s: capped at {RATE_CAP/1e6:g} MS/s because above it "
            f"MadHat's macb driver kills the link and the documented recovery is an ip link "
            f"bounce, which silently kills ts2phc for every agent. Tile the band instead.")

    from radiolock import radio
    from x310cap import X310

    centres = [float(c) * 1e6 for c in a.centres.split(",")]
    gains = [float(g) for g in a.gains.split(",")] if a.gains else [None]
    out = []
    with radio(a.who, a.what, device="usrp"):
        r = X310(addr=a.addr, rate=a.rate, freq=centres[0], subdev_match=a.subdev,
                 antenna=a.antenna, clock_source="external", time_source="external")
        try:
            c0 = r.conditions()
            print(f"  {c0['subdev']} ant={c0['antenna']} {c0['rate_hz']/1e6:g} MS/s  "
                  f"clk={c0['clock_source']}/{c0['time_source']} ref_locked={c0['ref_locked']} "
                  f"gain {c0['gain_db']}/{c0['gain_max_db']}")
            n = int(a.secs * r.rate)
            for g in gains:
                if g is not None:
                    r.set_gain_reduction(c0["gain_max_db"] - g) if hasattr(
                        r, "set_gain_reduction") else r.u.set_rx_gain(g, r.ch)
                    gnow = float(r.u.get_rx_gain(r.ch))
                else:
                    gnow = c0["gain_db"]
                for fc in centres:
                    r.set_freq(fc) if hasattr(r, "set_freq") else r.u.set_rx_freq(
                        __import__("uhd").types.TuneRequest(fc), r.ch)
                    fc_got = float(r.u.get_rx_freq(r.ch))
                    x, rep = r.capture(n)
                    if x is None:
                        print(f"    {fc/1e6:6.2f} MHz  CAPTURE FAILED {rep.get('errors')}")
                        continue
                    # THE X310 OPENS EVERY STREAM WITH A TRANSIENT (Caleb, 2026-10-06): sample ~26, i.e. 2 us in,
                    # reads 0.14-0.53 of full scale on a TERMINATED WBX at every tune and gain while the rest of
                    # the capture peaks at <=0.008.  So the whole-capture max measured the stream start, not the
                    # receiver's headroom.  Report the SETTLED peak (after 5 ms) as adc_peak and keep the transient
                    # beside it.  The feature catalogue is unaffected: the Hann window is ~0 at sample 26.
                    _a = np.abs(x); _n5 = int(0.005 * r.rate)
                    pk = float(_a[_n5:].max()); pk_start = float(_a[:_n5].max())
                    rows, meta = features(x, r.rate, fc_got, margin_db=a.margin,
                                         dc_guard_hz=a.dc_guard,
                                         usable_frac=a.usable_frac)
                    print(f"    centre {fc_got/1e6:6.3f} MHz  gain {gnow:4.1f}  "
                          f"peak {pk:.5f} (start {pk_start:.3f})  floor {meta['floor_dbfs_per_bin']:+.1f} dBFS/bin  "
                          f"clean={rep['clean']}  DC {meta['dc_spike_dbfs']:+.1f} dBFS  "
                          f"{len(rows)}{'(CAPPED)' if meta['capped'] else ''} feature(s) over "
                          f"floor+{a.margin:g} dB  (noise alone would reach "
                          f"+{meta['noise_max_db']:.1f})")
                    for q in sorted(rows, key=lambda z: -z["dbfs"])[:12]:
                        print(f"        {q['f_abs_hz']/1e6:10.6f} MHz  {q['dbfs']:+8.2f} dBFS "
                              f"({q['db_over_floor']:+.1f} over floor)")
                    out.append({"conditions": dict(c0, freq_hz=fc_got, gain_db=gnow),
                                "adc_peak": pk, "adc_peak_start_transient": pk_start, "clean": rep["clean"],
                                "meta": meta, "features": rows,
                                "capture_report": {k: v for k, v in rep.items()
                                                   if k != "errors"}})
        finally:
            r.close()

    if a.json:
        with open(a.json, "a") as fh:
            fh.write(json.dumps({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                 "what": a.what, "tiles": out}, default=str) + "\n")
        print(f"  appended to {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
