#!/usr/bin/env python3
"""Even/odd by SDP0 logic state, with enough sensitivity to survive a 10 dB pad.

WHY THE SINGLE-CAPTURE VERSION COULD NOT ANSWER THE PAD SWEEP.  At the 23 dB pad the comb is
10 dB weaker, and the SDP0-LOW state's even harmonics -- the weak ones -- went to the noise.  The
tell was not the even level itself, which looked like a comfortable 23 dB over the floor; it was
the CONTROL: delta_LOW read 463 +- 402 ps with a log-log slope of -0.198, against 236 +- 25 ps
and +1.083 at 13 dB.  A ratio that is flat in frequency with enormous scatter is what a
floor-limited estimate looks like, because a noise-dominated ratio is roughly constant with f and
delta = atan(r)/(pi*f) then falls as 1/f.  So the apparent collapse of the even step from
+7.11 dB to +2.13 dB was a SENSITIVITY LIMIT, and reading it as the answer would have been the
day's fourth artefact promoted to a mechanism.

WHAT MAKES THIS SENSITIVE ENOUGH, and it is a change of estimator, not just more data:

  * NO PER-SEGMENT MARGIN GATE.  Gating each segment on "is this line above the floor" discards
    exactly the segments that carry the information and biases what survives upward -- selecting
    on the statistic being measured.  Instead every segment's FLOOR-SUBTRACTED NET POWER is kept,
    including where it comes out NEGATIVE, because P - floor is an unbiased estimator of the line
    power and its negative excursions are what make the average unbiased.  Averaging N segments
    then reduces the estimate's noise as 1/sqrt(N) with no bias at any level.
  * SIGNIFICANCE, NOT MARGIN.  A harmonic is reported only if its mean net power exceeds 3x its
    own standard error across segments.  That is a statement about the ESTIMATE, which is what
    matters, rather than about one realisation of it.
  * MANY CAPTURES.  Each 4 s capture yields ~4 segments per state; the states are identified from
    SDP0's own signed edges in that same capture, so no phase is carried between captures.

Incoherent power averaging is used deliberately in preference to coherent averaging.  The comb
IS exactly 1 s periodic (1e9 mod 31250 == 0), and same-state segments are exactly 1 s apart, so
coherent averaging would give the full N in power rather than sqrt(N) -- but it assumes the
receiver and the comb hold relative phase across the whole run, and they are two GNSS-derived
clocks that are not phase-locked to each other. Buying 3 dB with an unchecked assumption is how
the last four artefacts got in.
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.expanduser("~/tools"))
import numpy as np

RATE = 12.5e6
COMB = 32000.0        # overridden by --comb


def peak_powers(x, rate, fc, freqs, search_hz):
    """Peak power within +-search_hz of each requested frequency, plus the median floor.

    Used for the BLANK CONTROL as well as for the comb lines, so both are measured by exactly
    the same estimator -- a windowed maximum over the same number of bins. Comparing a windowed
    max against anything computed a different way reintroduces the extreme-value bias the
    comparison exists to remove.
    """
    nfft = 1 << int(np.floor(np.log2(x.size)))
    w = np.asarray(x[:nfft], np.complex128) * np.hanning(nfft)
    P = np.abs(np.fft.fft(w)) ** 2 / (nfft * 0.5) ** 2
    binhz = rate / nfft
    med = float(np.median(P))
    k = max(2, int(search_hz / binhz))
    out = []
    for f in freqs:
        i0 = int(round((f - fc) / binhz))
        win = (np.arange(i0 - k, i0 + k + 1)) % nfft
        out.append(float(P[win].max()))
    return np.array(out), med, binhz


def signed_edges(re_part, rate):
    nb = int(0.001 * rate)
    m = (re_part.size // nb) * nb
    blk = re_part[:m].reshape(-1, nb).mean(axis=1)
    sg = (np.percentile(blk, 84.1) - np.percentile(blk, 15.9)) / 2.0
    thr = (3.0 + np.sqrt(2 * np.log(blk.size))) * sg
    hot = np.abs(blk) > thr
    ev, i = [], 0
    while i < hot.size:
        if hot[i]:
            j = i
            while j + 1 < hot.size and hot[j + 1]:
                j += 1
            w = blk[i:j + 1]
            a = int(np.argmax(np.abs(w)))
            ev.append({"t": (i + a) * 1e-3, "s": int(np.sign(w[a])), "amp": float(w[a])})
            i = j + 1
        else:
            i += 1
    T = re_part.size / rate
    ev = [e for e in ev if 0.025 <= e["t"] <= T - 0.025]      # stream start/stop settling
    gaps = [ev[k + 1]["t"] - ev[k]["t"] for k in range(len(ev) - 1)]
    ok = (len(ev) >= 4 and all(abs(g - 0.5) < 0.01 for g in gaps)
          and all(ev[k]["s"] != ev[k + 1]["s"] for k in range(len(ev) - 1)))
    return ev, gaps, ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--comb", type=float, default=32000.0,
                    help="PEROUT Hz on SDP1. Changing it MOVES THE COMB EPOCH -- a "
                         "material change needing a notice to every agent.")
    ap.add_argument("--restore-comb", type=float, default=None,
                    help="after the run, re-arm SDP1 to this frequency. Registered "
                         "BEFORE the arm so a crash in between still restores.")
    ap.add_argument("--arm", action="store_true",
                    help="arm SDP1 to --comb first, via sdpout.py")
    ap.add_argument("--captures", type=int, default=6)
    ap.add_argument("--secs", type=float, default=4.0)
    ap.add_argument("--win", type=float, default=0.40)
    ap.add_argument("--search-hz", type=float, default=25.0)
    ap.add_argument("--gain", type=float, default=0.0)
    ap.add_argument("--pad-comb-db", type=float, default=None, help="DECLARED, SDP1 -> port A")
    ap.add_argument("--pad-pps-db", type=float, default=3.0, help="DECLARED, SDP0 -> port B")
    ap.add_argument("--nsig", type=float, default=3.0)
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()

    global COMB
    COMB = a.comb
    from radiolock import radio
    from x310cap import X310
    from wwvrun import null_stamp, read_sdp_pins
    globals()["read_sdp_pins"] = read_sdp_pins
    from combdirect import measure_lines

    what = f"even/odd by SDP0 state, comb pad {a.pad_comb_db} dB DECLARED"
    with radio(a.who, what, device="usrp"), radio(a.who, f"comb for: {what}", device="comb"):
        if a.arm:
            import subprocess
            # /dev/ptp0 is crw------- root:root, so arming needs root. Without sudo this fails
            # at open() with EACCES -- which is SAFE (nothing is written) but it also meant the
            # restore-on-exit path failed identically, and a restore path that cannot run is not
            # a restore path. Both now go through sudo -n, and the restore is registered BEFORE
            # the arm so an exception between them still restores.
            cmd = ["sudo", "-n", sys.executable,
                   os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdpout.py"),
                   "/dev/ptp0", "perout", "--pin", "1", "--chan", "1", "--freq", str(a.comb)]
            restore_hz = a.restore_comb
            if restore_hz:
                def _restore(_c=list(cmd), _f=restore_hz):
                    _c[-1] = str(_f)
                    print(f"  RESTORING SDP1 to {_f/1e3:g} kHz")
                    rc = subprocess.run(_c).returncode
                    print(f"  restore exit {rc}; pins now " + str(read_sdp_pins()))
                    if rc != 0:
                        print("  *** RESTORE FAILED -- SDP1 IS NOT AT ITS NOMINAL FREQUENCY. "
                              "Send a change notice saying so.")
                import atexit
                atexit.register(_restore)          # registered BEFORE the arm, deliberately
            print(f"  arming SDP1 to {a.comb/1e3:g} kHz: {' '.join(cmd)}")
            subprocess.run(cmd, check=True)
            print(f"  armed; pins {read_sdp_pins()}")
        pins = read_sdp_pins()
        print(f"  pins: {pins}   adj {null_stamp(COMB, a.secs).get('adj_ppm')} ppm")
        for q in ("SDP0", "SDP1"):
            if pins.get(q, "").split()[:1] != ["2"]:
                raise SystemExit(f"RULE 1: {q} is not PEROUT (pins {pins})")
        print(f"  comb pad {a.pad_comb_db} dB DECLARED -> port A; PPS pad {a.pad_pps_db} dB "
              f"-> port B;  {a.captures} x {a.secs:g} s, {a.win*1e3:.0f} ms state windows, "
              f"search +-{a.search_hz:g} Hz")

        seg = {"HIGH": [], "LOW": []}            # per-segment dict n -> blank-subtracted power
        blanks = {"HIGH": [], "LOW": []}         # per-segment dict n -> blank power
        g64 = {"HIGH": [], "LOW": []}            # the FIXED 64 kHz grid, comb-independent
        floors = {"HIGH": [], "LOW": []}
        n_lo = n_hi = None
        for cap in range(a.captures):
            r = X310(addr="addr=192.168.10.2", rate=RATE, freq=0.0, subdev_match="LF",
                     antenna="A", clock_source="external", time_source="external")
            try:
                r.u.set_rx_gain(a.gain, r.ch)
                x, rep = r.capture(int(a.secs * r.rate))
                if x is None:
                    print(f"  capture {cap}: FAILED {rep.get('errors')}"); continue
                pk = float(np.abs(x).max()); cf = float(np.mean(np.abs(x) > 0.95))
                E, gaps, ok = signed_edges(np.real(x), r.rate)
                if not ok:
                    print(f"  capture {cap}: SDP0 edges not clean "
                          f"{[round(g,4) for g in gaps]} -- skipped"); del x; continue
                if n_lo is None:
                    n_lo, n_hi = int(np.ceil(0.6e6 / COMB)), int(5.0e6 / COMB)
                    print(f"  harmonics {n_lo}..{n_hi} of {COMB/1e3:g} kHz "
                          f"({n_lo*COMB/1e6:.3f}-{n_hi*COMB/1e6:.3f} MHz)")
                L = int(a.win * r.rate); used = 0
                for k in range(len(E) - 1):
                    st = "HIGH" if E[k]["s"] > 0 else "LOW"
                    mid = 0.5 * (E[k]["t"] + E[k + 1]["t"])
                    lo = int((mid - a.win / 2) * r.rate)
                    if lo < 0 or lo + L > x.size:
                        continue
                    ns_ = np.arange(n_lo, n_hi + 1)
                    fl_ = ns_ * COMB
                    fb_ = (ns_ + 0.5) * COMB       # BLANK: 16 kHz off every comb line
                    pl_, med_, _bh = peak_powers(x[lo:lo + L], r.rate, 0.0, fl_, a.search_hz)
                    pb_, _m2, _b2 = peak_powers(x[lo:lo + L], r.rate, 0.0, fb_, a.search_hz)
                    # THE BLANK IS THE RIGHT BACKGROUND, not the median of the spectrum. The
                    # median is the NOISE floor; what limits a weak even harmonic here is a
                    # forest of discrete receiver spurs ~20 dB above that median, which the
                    # median cannot see and median-subtraction cannot remove. Sampling the same
                    # estimator half a comb spacing away -- where no comb line, and no +-4.4 kHz
                    # PM sideband, can reach -- measures spurs and noise together, as found.
                    d = {int(n): float(pl_[i] - pb_[i]) for i, n in enumerate(ns_)}
                    db = {int(n): float(pb_[i]) for i, n in enumerate(ns_)}
                    # THE DISCRIMINATOR: the 64 kHz grid (even harmonics of a 32 kHz comb) is
                    # measured whatever --comb is set to. If the mystery family follows the comb
                    # it vanishes from this fixed grid; if it stays, it is not comb-derived.
                    # THE BLANK OFFSET MUST NOT LAND ON A LINE OF EITHER GRID. The first
                    # version used +32 kHz, which is exactly an ODD harmonic of a 32 kHz comb at
                    # -85 dBFS, so it subtracted a strong line and declared 0 of 69 bins
                    # significant while the identical frequencies measured as even harmonics read
                    # -118 dBFS at 68 of 69. Same frequencies, opposite verdict, purely from where
                    # the background was sampled. Four offsets are used and the MEDIAN taken, so
                    # one of them landing on something cannot decide the answer.
                    f64 = np.arange(10, 79) * 64000.0
                    p64, _m3, _b3 = peak_powers(x[lo:lo + L], r.rate, 0.0, f64, a.search_hz)
                    _bl = []
                    for off in (-13000.0, -11000.0, 11000.0, 13000.0):
                        _p, _m4, _b4 = peak_powers(x[lo:lo + L], r.rate, 0.0,
                                                   f64 + off, a.search_hz)
                        _bl.append(_p)
                    pb64 = np.median(np.vstack(_bl), axis=0)
                    g64[st].append({int(v/64000.0): float(p64[i] - pb64[i])
                                    for i, v in enumerate(f64)})
                    seg[st].append(d); blanks[st].append(db)
                    floors[st].append(10*np.log10(med_)); used += 1
                print(f"  capture {cap}: peak {pk:.5f} clip {cf*100:.4f}% clean={rep['clean']}"
                      f"  {len(E)} edges, {used} segments")
                del x
            finally:
                r.close()

        print(f"\n  segments: HIGH {len(seg['HIGH'])}, LOW {len(seg['LOW'])}")
        if min(len(seg["HIGH"]), len(seg["LOW"])) < 4:
            raise SystemExit("too few segments to average; nothing reported.")

        out = {"pad_comb_db_declared": a.pad_comb_db, "pad_pps_db_declared": a.pad_pps_db,
               "captures": a.captures, "secs": a.secs, "win_s": a.win,
               "search_hz": a.search_hz, "gain_db": a.gain, "nsig": a.nsig, "states": {}}
        for st in ("HIGH", "LOW"):
            ns = len(seg[st])
            mean, se = {}, {}
            for n in range(n_lo, n_hi + 1):
                v = np.array([d[n] for d in seg[st] if n in d])
                if v.size < 4:
                    continue
                mean[n] = float(v.mean()); se[n] = float(v.std(ddof=1) / np.sqrt(v.size))
            sig = {n: (mean[n] > a.nsig * se[n]) for n in mean}
            odd = [10*np.log10(mean[n]) for n in mean if n % 2 and sig[n]]
            eve = [10*np.log10(mean[n]) for n in mean if n % 2 == 0 and sig[n]]
            n_eve_tot = sum(1 for n in mean if n % 2 == 0)
            bl = {}
            for n in mean:
                v = np.array([d[n] for d in blanks[st] if n in d])
                if v.size:
                    bl[n] = float(v.mean())
            bl_ev = [10*np.log10(bl[n]) for n in bl if n % 2 == 0 and bl[n] > 0]
            print(f"\n  SDP0 {st}: {ns} segments, noise-median floor "
                  f"{np.mean(floors[st]):+.1f} dBFS/bin, BLANK background "
                  f"{np.median(bl_ev):+.1f} dBFS "
                  f"({np.median(bl_ev)-np.mean(floors[st]):+.1f} dB above the median)")
            print(f"    ODD  median {np.median(odd):+8.2f} dBFS  ({len(odd)} significant)")
            print(f"    EVEN median {np.median(eve):+8.2f} dBFS  ({len(eve)} of {n_eve_tot} "
                  f"significant at {a.nsig:g} sigma)")
            f_, rr_ = [], []
            for n in sorted(mean):
                if n % 2 or (n-1) not in mean or (n+1) not in mean:
                    continue
                if not (sig[n] and sig[n-1] and sig[n+1]):
                    continue
                q = np.sqrt(mean[n]) / np.sqrt(0.5*(mean[n-1] + mean[n+1]))
                if 0 < q < 0.9:
                    f_.append(n*COMB); rr_.append(q)
            f_ = np.array(f_); rr_ = np.array(rr_)
            if f_.size > 3:
                dl = np.arctan(rr_)/(np.pi*f_)*1e12
                sl = float(np.polyfit(np.log10(f_), np.log10(rr_), 1)[0])
                print(f"    delta {np.median(dl):7.1f} +- {np.std(dl):5.1f} ps over "
                      f"{f_.min()/1e6:.2f}-{f_.max()/1e6:.2f} MHz,  slope {sl:+.3f},  n={f_.size}")
            else:
                dl, sl = np.array([np.nan]), float("nan")
                print(f"    delta: NOT MEASURABLE -- only {f_.size} harmonics significant")
            out["states"][st] = {"n_segments": ns, "floor_mean": float(np.mean(floors[st])),
                                 "odd_med": float(np.median(odd)), "even_med": float(np.median(eve)),
                                 "n_even_sig": len(eve), "n_even_tot": n_eve_tot,
                                 "delta_ps_med": float(np.median(dl)),
                                 "delta_ps_sd": float(np.std(dl)), "slope": sl,
                                 "f_hz": f_.tolist(), "ratio": rr_.tolist(),
                                 "blank_med_dbfs": float(np.median(bl_ev)),
                                 "blank": {str(n): bl[n] for n in bl},
                                 "mean": {str(n): mean[n] for n in mean},
                                 "se": {str(n): se[n] for n in se}}
        print(f"\n  --- the FIXED 64 kHz grid (independent of --comb = {COMB/1e3:g} kHz) ---")
        for st in ("HIGH", "LOW"):
            mm, ss = {}, {}
            for k in range(10, 79):
                v = np.array([d[k] for d in g64[st] if k in d])
                if v.size >= 4:
                    mm[k] = float(v.mean()); ss[k] = float(v.std(ddof=1)/np.sqrt(v.size))
            sig = [k for k in mm if mm[k] > a.nsig*ss[k]]
            lv = [10*np.log10(mm[k]) for k in sig]
            print(f"    SDP0 {st}: {len(sig)} of {len(mm)} bins significant"
                  + (f", median {np.median(lv):+.2f} dBFS, "
                     f"0.64-1.5 MHz median "
                     f"{np.median([10*np.log10(mm[k]) for k in sig if 10 <= k <= 23]):+.2f}"
                     if sig else ""))
            out.setdefault("grid64", {})[st] = {"n_sig": len(sig), "n_tot": len(mm),
                                                "mean": {str(k): mm[k] for k in mm}}
        h, l = out["states"]["HIGH"], out["states"]["LOW"]
        print(f"\n  FLOOR HIGH-LOW {h['floor_mean']-l['floor_mean']:+.2f} dB    "
              f"ODD {h['odd_med']-l['odd_med']:+.3f} dB    "
              f"EVEN {h['even_med']-l['even_med']:+.2f} dB")
        print(f"  split  HIGH {h['odd_med']-h['even_med']:+.2f} dB    "
              f"LOW {l['odd_med']-l['even_med']:+.2f} dB")
        if a.json:
            with open(a.json, "a") as fh:
                fh.write(json.dumps(out, default=str) + "\n")
            print(f"\n  appended to {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
