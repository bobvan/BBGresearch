#!/usr/bin/env python3
"""Phase 2: the comb measured DIRECTLY into a known receiver through a known attenuator.

No combiner, no antenna, no PPS -- one variable.  This is the first measurement on this bench
of the watermark against a receiver whose own spectrum has been catalogued (Phase 1), so a
feature here can be attributed instead of guessed at.

WHY LINES ARE MEASURED INDIVIDUALLY RATHER THAN FOLDED.  A fold needs rate/comb to be an exact
integer, and on the X310 that forces a bad choice: rate = 200e6/D and rate/32000 = 6250/D, but
6250 = 2*5^5 carries only ONE factor of two, so no D gives both an EVEN decimation (which is
what enables the halfband filters) and an EVEN fold ratio (which is what preserves harmonic
parity under aliasing).  D=25 gives ratio 250 but NO halfbands; D=50 gives halfbands but ratio
125, odd.  Measuring each line with the fine estimator needs no integer ratio at all, so
D=16 -> 12.5 MS/s with THREE halfbands becomes available: the best anti-aliasing the DDC
offers, which is the property the LFRX was chosen for in the first place.

WHAT IS MEASURED, against the protocol's list:
  * LINE POSITIONS -- exact multiples of the PEROUT frequency, in the X310's reference-locked
    timebase?  The comb comes from the PHC (GNSS-steered via ts2phc) and the receiver from the
    GNSSDO+ 10 MHz: both GNSS-derived, different paths, so agreement is a result not a given.
  * SPACING -- a 50% duty square has ODD harmonics only, so the LINE SPACING should be 2x the
    PEROUT frequency.  Verified here rather than assumed; it is regime-dependent.
  * ENVELOPE -- the 1/f roll-off, and where the comb runs out.
  * PARITY WITH ITS n-DEPENDENCE, across n = 40..350 IN ONE CAPTURE.  That range is the whole
    point of this receiver: 8.75x in n from a single acquisition, with no retune, no pad change
    and no session boundary between the ends of the sweep -- so the n-dependence cannot be
    confounded by anything that drifts between captures.  A duty error requires the even/odd
    ratio to grow as n; anything flat in n is not duty.

Levels are ABSOLUTE dBFS.  Harmonics are indexed by ABSOLUTE number, never by offset from a
fitted grid origin -- the origin's own parity is set by the tune and silently flips the labels.
"""
import argparse, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

RATE_CAP = 12.5e6          # ts2phc safety rule, see rxbaseline


def measure_lines(x, rate, fc, comb_hz, n_lo, n_hi, search_hz=400.0):
    """Amplitude and exact frequency of each harmonic n_lo..n_hi.  Absolute dBFS."""
    nfft = 1 << int(np.floor(np.log2(x.size)))
    w = np.asarray(x[:nfft], np.complex128) * np.hanning(nfft)
    X = np.fft.fft(w)
    P = np.abs(X) ** 2 / (nfft * 0.5) ** 2
    L = np.log(P + 1e-300)
    binhz = rate / nfft
    med = float(np.median(P))
    rows = []
    for n in range(n_lo, n_hi + 1):
        f_abs = n * comb_hz
        f_bb = f_abs - fc
        if abs(f_bb) > 0.40 * rate:          # outside the flat region; level not comparable
            continue
        i0 = int(round(f_bb / binhz))
        k = max(2, int(search_hz / binhz))
        win = (np.arange(i0 - k, i0 + k + 1)) % nfft
        j = int(np.argmax(P[win]))
        # parabolic interpolation on the log magnitude, as combrun.peak_at does
        a, b, c = L[win[max(j-1, 0)]], L[win[j]], L[win[min(j+1, len(win)-1)]]
        den = a - 2*b + c
        d = 0.5 * (a - c) / den if den != 0 else 0.0
        f_meas = fc + (i0 + (j - k) + d) * binhz
        rows.append({"n": n, "f_nominal_hz": f_abs, "f_measured_hz": f_meas,
                     "offset_hz": f_meas - f_abs,
                     "dbfs": float(10 * np.log10(P[win][j])),
                     "db_over_floor": float(10 * np.log10(P[win][j] / med)),
                     "found_hz_from_target": (j - k + d) * binhz})
    return rows, {"nfft": nfft, "binhz": binhz, "floor_dbfs": float(10*np.log10(med)),
                  "search_hz": search_hz}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--subdev", default="LF")
    ap.add_argument("--antenna", default="A")
    ap.add_argument("--rate", type=float, default=12.5e6)
    ap.add_argument("--freq", type=float, default=6.25e6)
    ap.add_argument("--secs", type=float, default=1.0)
    ap.add_argument("--comb", type=float, default=32000.0, help="PEROUT Hz")
    ap.add_argument("--pad-db", type=float, default=None,
                    help="the attenuator between SDP1 and the receiver, in dB. DECLARED, not "
                         "read back -- there is no readback, so it is a claim about hardware "
                         "state. A restored pad is not the same pad (measured 2026-09-24).")
    ap.add_argument("--gain", type=float, default=None)
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="Phase 2 comb direct through a known pad")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()          # -h returns here, before ANY hardware is touched

    if a.rate > RATE_CAP:
        raise SystemExit(f"refusing {a.rate/1e6:g} MS/s: capped at {RATE_CAP/1e6:g} because the "
                         f"recovery from the resulting link death is an ip link bounce, which "
                         f"silently kills ts2phc for every agent.")

    from radiolock import radio
    from x310cap import X310
    from wwvrun import null_stamp, read_sdp_pins

    with radio(a.who, a.what, device="usrp"), \
         radio(a.who, f"comb for: {a.what}", device="comb"):
        pins = read_sdp_pins()
        stamp = null_stamp(a.comb, a.secs)
        if pins.get("SDP1", "").split()[0] != "2":
            raise SystemExit(f"RULE 1: SDP1 is not PEROUT (pins {pins}); refusing to analyse a "
                             f"comb that is not being generated.")
        r = X310(addr=a.addr, rate=a.rate, freq=a.freq, subdev_match=a.subdev,
                 antenna=a.antenna, clock_source="external", time_source="external")
        try:
            if a.gain is not None:
                r.u.set_rx_gain(a.gain, r.ch)
            c = r.conditions(); c["gain_db"] = float(r.u.get_rx_gain(r.ch))
            print(f"  {c['subdev']} ant={c['antenna']} {c['rate_hz']/1e6:g} MS/s "
                  f"centre {c['freq_hz']/1e6:g} MHz gain {c['gain_db']}  "
                  f"clk={c['clock_source']} ref_locked={c['ref_locked']}")
            print(f"  comb {a.comb/1e3:g} kHz, pad {a.pad_db if a.pad_db is not None else '?'}"
                  f" dB DECLARED, adj {stamp.get('adj_ppm')} ppm, f_m "
                  f"{stamp.get('f_m_hz', float('nan')):.2f} Hz, pins {pins}")
            n = int(a.secs * r.rate)
            x, rep = r.capture(n)
            if x is None:
                raise SystemExit(f"capture failed: {rep.get('errors')}")
            pk = float(np.abs(x).max())
            n_lo = int(np.ceil((a.freq - 0.40 * a.rate) / a.comb))
            n_hi = int((a.freq + 0.40 * a.rate) / a.comb)
            rows, meta = measure_lines(x, r.rate, c["freq_hz"], a.comb, max(1, n_lo), n_hi)
            print(f"  ADC peak {pk:.5f}  clean={rep['clean']}  floor {meta['floor_dbfs']:+.1f} "
                  f"dBFS/bin  bin {meta['binhz']:.3f} Hz  harmonics {rows[0]['n']}..{rows[-1]['n']}")

            odd = [q for q in rows if q["n"] % 2 == 1]
            eve = [q for q in rows if q["n"] % 2 == 0]
            det = [q for q in rows if q["db_over_floor"] > 15.0]
            print(f"  {len(det)} of {len(rows)} harmonics above floor+15 dB; "
                  f"ODD median {np.median([q['dbfs'] for q in odd]):+.2f} dBFS, "
                  f"EVEN median {np.median([q['dbfs'] for q in eve]):+.2f} dBFS, "
                  f"split {np.median([q['dbfs'] for q in odd]) - np.median([q['dbfs'] for q in eve]):+.2f} dB")
            print(f"\n  {'n':>5} {'f nominal':>13} {'offset Hz':>11} {'dBFS':>9} "
                  f"{'over floor':>11}  parity")
            for q in rows[:6] + rows[len(rows)//2 - 2: len(rows)//2 + 2] + rows[-6:]:
                print(f"  {q['n']:5d} {q['f_nominal_hz']/1e6:13.6f} {q['offset_hz']:+11.4f} "
                      f"{q['dbfs']:+9.2f} {q['db_over_floor']:+11.1f}  "
                      f"{'odd' if q['n'] % 2 else 'even'}")
            if a.json:
                with open(a.json, "a") as fh:
                    fh.write(json.dumps({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                         "what": a.what, "conditions": c,
                                         "comb_hz": a.comb, "pad_db_declared": a.pad_db,
                                         "comb_null": stamp, "sdp_pins": pins,
                                         "adc_peak": pk, "clean": rep["clean"],
                                         "meta": meta, "lines": rows}, default=str) + "\n")
                print(f"\n  appended to {a.json}")
        finally:
            r.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
