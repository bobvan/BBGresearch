#!/usr/bin/env python3
"""Phase 5 step 2: the comb AND the PPS together, through the resistive combiner.

This is the measurement the retracted "the PPS suppresses the comb's even harmonics by
8-9 dB" claim needed and never had.  That claim rested on comparing SDP0 driven against
SDP0 set to func=NONE, and a disarmed PEROUT latches to an UNDEFINED level -- reproducible
to 0.16 dB within a run and 12 dB across runs with the sign reversing.  So the control arm
was not "no PPS", it was "an unknown DC level", and nothing can be concluded from it.

WHAT REPLACES THE BROKEN CONTROL.  Two controls, neither of which needs a pin disarmed:

  (a) WITHIN ONE CAPTURE, two equal-length contiguous segments -- one containing a PPS
      transient, one containing none.  Same gain, same wiring, same capture, same second.
      If the even family reads differently in the two, the difference is PPS energy landing
      in the even windows, NOT the PPS changing the comb.  A linear passive combiner CANNOT
      act on harmonic parity, so "the PPS suppresses the evens" is a priori impossible; the
      only question is how the PPS CONTAMINATES the even measurement, and this separates it.
      Segments must be CONTIGUOUS, not gated-with-holes: punching holes in the time series
      multiplies by a window and smears every line, which is the artefact we are testing for.

  (b) ACROSS RUNS, against step 1 (comb alone through the same combiner, port B terminated).
      That comparison has TWO variables, not one -- the PPS appears AND port B's source
      impedance changes from a 50 ohm terminator to a driver behind a 3 dB pad.  The pad is
      what makes this tolerable: a 3 dB pad improves whatever return loss the driver has by
      at least 6 dB, so port B looks more like 50 ohms driven than it would undriven.  The
      odd family's insertion loss is the readout: it was +6.17 dB in step 1 with sd 0.01, so
      a change in port B's impedance shows up there, separately from anything parity-selective.

HEADROOM IS MEASURED, NOT ASSUMED.  The PPS at 13 dB direct peaked at 0.92 full scale.  Through
3 dB plus the combiner's measured 6.17 dB it is 3.83 dB HOTTER than that, i.e. ~1.43, which
clips.  Dropping the receiver from gain 6 to gain 0 buys 6 dB and costs nothing, because the
LFRX noise floor TRACKS the gain step (-145.7 -> -151.5 dBFS/bin measured), so the comb's
margin over the floor is unchanged.  This script PROBES both gains, reports the clip fraction
explicitly, and refuses to analyse a capture that clipped -- clipping generates products that
land ON the even harmonics, which is precisely the quantity in question.

RULE 1 is enforced from the RF, not from the pins: the comb must show its harmonics above the
floor, and the PPS must show TWO transients per second at 500 +- 50 ms spacing.  A pin reading
"2 0" proves the driver accepted a PEROUT request and nothing else -- the period cannot be read
back.
"""
import argparse, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

from combdirect import measure_lines, RATE_CAP

CLIP = 0.95          # |x| above this counts as clipped


def envelope(x, rate, block_s=0.001):
    """Mean |x| in block_s blocks.  Returns (env, block_samples)."""
    nb = max(1, int(round(block_s * rate)))
    m = (x.size // nb) * nb
    return np.abs(x[:m]).reshape(-1, nb).mean(axis=1), nb


def find_events(env, nb, rate, k=3.0):
    """Blocks above a QUIET baseline, clustered into events.

    Returns (events, baseline, scale, hot_frac).  Each event is
    {i0, i1, t0_s, t1_s, dur_ms, peak}.

    THE BASELINE IS A LOW QUANTILE, NOT THE MEDIAN, and that is not fastidiousness -- the
    median version of this function FAILED the case built to break it.  With the median as
    baseline and the MAD as scale, a record whose transients occupy MORE than half the blocks
    has its own baseline pulled up into the transient, the threshold rises with it, and the
    function then reports a small number of plausible-looking events in the WRONG places.  It
    does not error; it returns events.  So the detector's assumption ("transients are a
    minority") was load-bearing and unstated, which is exactly the shape of a safeguard that
    passes and never fires.  Using the 25th percentile as the baseline and the MAD of only the
    lower half as the scale makes the estimate of "quiet" immune to how much of the record is
    loud, and the hot_frac return then states the assumption as a number the caller can check.

    Deliberately reports what it finds rather than asserting a shape: at centre 6.25 MHz the
    PPS edge may appear as a few-sample impulse (broadband edge content) rather than the
    5.24 ms exponential the LFRX high-pass imposes near DC, and the script must not presume
    which.
    """
    # THE THRESHOLD MUST KNOW HOW MANY BLOCKS IT SCREENS.  With ~1000 blocks in a second,
    # a fixed "8 sigma" phrased against a robust scale that UNDERESTIMATES sigma fires on the
    # noise: the first version of this line reported 3 events in a record built with exactly 2.
    # The max of N standard normals sits near sqrt(2 ln N) -- 3.72 for N = 1000 -- so a gate
    # below that passes empty blocks by construction, which is the window-maximum-versus-median
    # error in another costume.  k_eff therefore grows with N.
    q05, q30 = (float(np.percentile(env, q)) for q in (5, 30))
    sigma = (q30 - q05) / 1.1205                 # z(0.30) - z(0.05); uses only the LOWEST 30%
    base = q05 + 1.6449 * sigma                  # ... so it survives a majority-loud record
    if sigma <= 0:
        return [], base, 0.0, 0.0
    k_eff = k + float(np.sqrt(2.0 * np.log(max(2, env.size))))
    hot = env > base + k_eff * sigma
    hot_frac = float(hot.mean())
    scale = sigma
    ev, i = [], 0
    while i < hot.size:
        if hot[i]:
            j = i
            while j + 1 < hot.size and hot[j + 1]:
                j += 1
            ev.append({"i0": i, "i1": j,
                       "t0_s": i * nb / rate, "t1_s": (j + 1) * nb / rate,
                       "dur_ms": (j - i + 1) * nb / rate * 1e3,
                       "peak": float(env[i:j + 1].max())})
            i = j + 1
        else:
            i += 1
    return ev, base, scale, hot_frac


def _cluster(a, thr, rate, ref, merge_us):
    idx = np.flatnonzero(a > thr)
    gap = max(1, int(merge_us * 1e-6 * rate))
    ev = []
    if idx.size:
        brk = np.flatnonzero(np.diff(idx) > gap)
        for s0, e0 in zip(np.concatenate(([0], brk + 1)), np.concatenate((brk, [idx.size - 1]))):
            i0, i1 = int(idx[s0]), int(idx[e0])
            pk = float(a[i0:i1 + 1].max())
            ev.append({"i0": i0, "i1": i1, "t0_s": i0 / rate, "t1_s": (i1 + 1) / rate,
                       "width_us": (i1 - i0 + 1) / rate * 1e6, "peak": pk,
                       "over_comb_db": 20 * float(np.log10(pk / ref)) if ref > 0 else None})
    return ev


RATIOS = (1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0, 8.0, 10.0)


def find_pps_impulses(x, rate, merge_us=50.0, max_events=100):
    """The PPS edges, as IMPULSES standing above the comb's own impulses.

    Returns (events, comb_ref, threshold, ladder).

    WHAT THIS BAND ACTUALLY CONTAINS, which the first version of this script got wrong.  A
    square wave observed through 0-12.5 MHz is not a square wave: every edge becomes a short
    impulse whose width is set by the receiver bandwidth, ~2 samples at 12.5 MS/s.  So a 32 kHz
    comb delivers 64,000 impulses per second (two edges per period) and the 1 Hz PPS delivers
    two more.  The 5.24 ms exponential the LFRX's 30.36 Hz high-pass imposes lives near DC and
    is 6.25 MHz outside this passband -- looking for a 6 ms transient here finds nothing, and
    averaging |x| in 1 ms blocks dilutes a 2-sample impulse by 12,500x.  The first detector
    therefore reported seven "events" at 89 ms spacing, which is neither the comb nor the PPS.

    THE THRESHOLD IS CHOSEN FROM A COUNT-VERSUS-THRESHOLD LADDER, NOT FIXED.  The second
    version used a flat 4x the comb's impulse level, and on the real capture the comb sits at
    0.131 and the PPS at 0.534 -- a ratio of 4.07.  A gate at 4.0 against a true separation of
    4.07 is a coin toss dressed as a criterion, and it duly found 2 on the bench and 0 on the
    synthetic case.  A genuinely separated population shows a PLATEAU: the event count stays
    put while the threshold moves over a wide range, because there is nothing in between.  So
    sweep the threshold, take the widest plateau with a plausible number of events, and report
    the whole ladder so the choice can be checked rather than trusted.  This is the same
    discipline that dissolved the "605 impulsive transients" claim, where the count was 2.00/s
    at every threshold from 1% to 60% of peak -- one population, not two.
    """
    a = np.abs(x)
    ref = float(np.percentile(a, 99.9))          # the comb's own impulse population
    ladder = []
    for r in RATIOS:
        ev = _cluster(a, r * ref, rate, ref, merge_us)
        ladder.append({"ratio": r, "thr": r * ref, "n": len(ev)})
    # widest run of equal, plausible, non-zero counts
    best = None
    i = 0
    while i < len(ladder):
        j = i
        while j + 1 < len(ladder) and ladder[j + 1]["n"] == ladder[i]["n"]:
            j += 1
        n = ladder[i]["n"]
        # A PLATEAU IS THREE CONSECUTIVE RATIOS, NOT ONE.  With one ratio allowed, the
        # single largest sample in the record forms its own "plateau" of width zero and the
        # function reports the PPS as separable when the record maximum is only 1.54x the
        # comb's own impulses -- which it did.  A separated population survives the threshold
        # being moved; a lone sample does not.
        if 0 < n <= max_events and (j - i) >= 2 and (best is None or (j - i) > (best[1] - best[0])):
            best = (i, j)
        i = j + 1
    if best is None:
        return [], ref, None, ladder
    i, j = best
    thr = float(np.sqrt(ladder[i]["thr"] * ladder[j]["thr"]))   # midpoint of the plateau
    return _cluster(a, thr, rate, ref, merge_us), ref, thr, ladder


def pick_segments(x, rate, events, nb, seg_s, pad_ms=20.0):
    """A HOT segment centred on the largest event and a QUIET segment containing none.

    Both exactly seg_s long so their bin widths and hence their floors match; the split is a
    ratio of medians and so survives the bin width being coarser than the full capture's.
    """
    n = int(seg_s * rate)
    if n >= x.size:
        return None, None, "capture shorter than the requested segment"
    pad = int(pad_ms * 1e-3 * rate)
    spans = [(int(e["t0_s"] * rate) - pad, int(e["t1_s"] * rate) + pad) for e in events]

    hot = None
    if events:
        big = max(events, key=lambda e: e["peak"])
        c = int(0.5 * (big["t0_s"] + big["t1_s"]) * rate)
        s = min(max(0, c - n // 2), x.size - n)
        hot = (s, s + n)

    quiet = None
    step = max(1, n // 20)
    for s in range(0, x.size - n + 1, step):
        if all(b <= s or a >= s + n for a, b in spans):
            quiet = (s, s + n)
            break
    return hot, quiet, None


def split_of(rows):
    odd = [q["dbfs"] for q in rows if q["n"] % 2 == 1]
    eve = [q["dbfs"] for q in rows if q["n"] % 2 == 0]
    if not odd or not eve:
        return None
    o, e = float(np.median(odd)), float(np.median(eve))
    return {"odd_median_dbfs": o, "even_median_dbfs": e, "split_db": o - e,
            "n_odd": len(odd), "n_even": len(eve)}


def delta_ps(rows, comb_hz, f_min=5e6):
    """Edge asymmetry as an ABSOLUTE TIME, from even/odd at matched n.

    A 50% square with its falling edge late by delta gives harmonic amplitude
    |sin(pi*n*(0.5 + delta/T))|/n, so odd -> |cos(pi*delta*f_n)| ~ 1 and even ->
    |sin(pi*delta*f_n)|.  The ratio at matched n is therefore |tan(pi*delta*f_n)|, which
    depends on the harmonic FREQUENCY and the absolute offset in SECONDS -- not on n
    independently.  Reporting a duty fraction instead makes the number comb-frequency
    dependent and not comparable between runs, which is the error corrected on 2026-09-24.

    The odd envelope is interpolated at each even n as the mean of its two odd neighbours
    in dB (a geometric mean in amplitude), which removes the 1/f envelope locally.
    """
    by_n = {q["n"]: q for q in rows}
    out = []
    for n, q in by_n.items():
        if n % 2 or n - 1 not in by_n or n + 1 not in by_n:
            continue
        f = n * comb_hz
        if f < f_min:
            continue
        d_db = q["dbfs"] - 0.5 * (by_n[n - 1]["dbfs"] + by_n[n + 1]["dbfs"])
        r = 10 ** (d_db / 20.0)                      # dbfs is POWER dB -> /20 for amplitude
        if not (0 < r < 0.9):                        # tan() near its pole is uninformative
            continue
        out.append({"n": n, "f_hz": f, "ratio": r,
                    "delta_s": float(np.arctan(r) / (np.pi * f))})
    if not out:
        return None
    d = np.array([q["delta_s"] for q in out])
    return {"n_used": len(out), "delta_ps_median": float(np.median(d) * 1e12),
            "delta_ps_mad": float(np.median(np.abs(d - np.median(d))) * 1.4826 * 1e12),
            "f_min_hz": f_min}


def analyse(x, rate, fc, comb_hz, label):
    n_lo = int(np.ceil((fc - 0.40 * rate) / comb_hz))
    n_hi = int((fc + 0.40 * rate) / comb_hz)
    rows, meta = measure_lines(x, rate, fc, comb_hz, max(1, n_lo), n_hi)
    sp = split_of(rows)
    det = sum(1 for q in rows if q["db_over_floor"] > 15.0)
    pk = float(np.abs(x).max())
    clip = float(np.mean(np.abs(x) > CLIP))
    print(f"  {label:<22} peak {pk:.5f} clip {clip*100:.4f}%  floor {meta['floor_dbfs']:+.1f} "
          f"dBFS/bin  bin {meta['binhz']:.3f} Hz  {det}/{len(rows)} over floor+15")
    if sp:
        print(f"  {'':<22} ODD {sp['odd_median_dbfs']:+.2f}  EVEN {sp['even_median_dbfs']:+.2f}"
              f"  split {sp['split_db']:+.2f} dB")
    dl = delta_ps(rows, comb_hz)
    if dl:
        print(f"  {'':<22} delta above {dl['f_min_hz']/1e6:g} MHz "
              f"{dl['delta_ps_median']:.1f} +- {dl['delta_ps_mad']:.1f} ps  (n={dl['n_used']})")
    return {"label": label, "adc_peak": pk, "clip_frac": clip, "meta": meta,
            "split": sp, "delta": dl, "n_detected": det, "n_total": len(rows), "lines": rows}



def selftest():
    """Every check here must FIRE on a case constructed to break it, not merely pass.

    A safeguard that exists and passes is not evidence; only one that has fired is.
    """
    import math
    rate = 1_000_000.0
    fails = []

    def chk(name, cond, detail=""):
        print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  -- {detail}" if detail else ""))
        if not cond:
            fails.append(name)

    # ---- 1. delta_ps against a KNOWN synthetic offset -------------------------------
    # Build rows from the analytic model with delta = 400 ps and check it is recovered.
    # A constant estimator offset is invisible to any self-comparison, so the truth must
    # be synthetic and known (constant-offset-needs-known-truth).
    comb = 32000.0
    for truth_ps in (100.0, 400.0, 1500.0):
        d = truth_ps * 1e-12
        rows = []
        for n in range(40, 352):
            f = n * comb
            amp = abs(math.sin(math.pi * n * (0.5 + d * comb))) / n
            rows.append({"n": n, "dbfs": 20 * math.log10(amp + 1e-300),
                         "db_over_floor": 99.0})
        got = delta_ps(rows, comb)
        err = abs(got["delta_ps_median"] - truth_ps)
        chk(f"delta_ps recovers {truth_ps:g} ps", err < 0.02 * truth_ps,
            f"got {got['delta_ps_median']:.2f} ps +- {got['delta_ps_mad']:.2f} (n={got['n_used']})")

    # delta_ps must return None, not a number, when no even harmonic is usable
    rows = [{"n": n, "dbfs": -50.0, "db_over_floor": 99.0} for n in range(41, 60, 2)]
    chk("delta_ps returns None with no even harmonics", delta_ps(rows, comb) is None)

    # and it must DISCARD ratios near the tan() pole rather than report a wild delta
    rows = [{"n": n, "dbfs": (0.0 if n % 2 else -0.1), "db_over_floor": 99.0}
            for n in range(40, 60)]
    chk("delta_ps discards ratios near the tan pole", delta_ps(rows, comb) is None,
        "even/odd ~ 1 means tan is at its pole and delta is unrecoverable")

    # ---- 2. find_events on a constructed two-transient second ----------------------
    n = int(1.0 * rate)
    x = (np.random.normal(0, 1e-3, n) + 1j * np.random.normal(0, 1e-3, n)).astype(np.complex64)
    for t in (0.120, 0.620):                       # 500 ms apart, as a 1 Hz 50% square gives
        i = int(t * rate)
        x[i:i + int(0.006 * rate)] += 0.3          # 6 ms transient
    env, nb = envelope(x, rate)
    ev, base, scale, hf = find_events(env, nb, rate)
    chk("find_events finds exactly 2 transients", len(ev) == 2, f"found {len(ev)}")
    if len(ev) == 2:
        gap = ev[1]["t0_s"] - ev[0]["t0_s"]
        chk("find_events gap is 500 ms", abs(gap - 0.5) < 0.005, f"{gap*1e3:.1f} ms")

    # it must find NOTHING in pure noise -- the arm that would report a PPS that is absent
    y = (np.random.normal(0, 1e-3, n) + 1j * np.random.normal(0, 1e-3, n)).astype(np.complex64)
    env2, nb2 = envelope(y, rate)
    ev2, _, _, _ = find_events(env2, nb2, rate)
    chk("find_events finds no transient in pure noise", len(ev2) == 0, f"found {len(ev2)}")


    # ---- 2b. find_pps_impulses: the detector that replaced the envelope one --------
    # A comb-like impulse train at 64 kHz plus two PPS impulses 12 dB above it, which is
    # what this band actually contains.  The arm that MUST fire: comb impulses alone, where
    # reporting any PPS at all would be a false positive on the dominant population.
    rate2 = 12_500_000.0
    n2 = int(1.0 * rate2)
    xc = (np.random.normal(0, 3e-4, n2) + 1j*np.random.normal(0, 3e-4, n2)).astype(np.complex64)
    step = int(round(rate2 / 64000.0))
    xc[::step] += 0.13                                  # the comb's own impulses
    ev, ref, thr, lad = find_pps_impulses(xc, rate2)
    chk("find_pps_impulses reports NO PPS in a comb-only record", len(ev) == 0,
        f"found {len(ev)}, comb ref {ref:.4f}")
    for t in (0.137, 0.637):
        xc[int(t * rate2)] += 0.40                      # PPS, ~10 dB above the comb
    ev, ref, thr, lad = find_pps_impulses(xc, rate2)
    chk("find_pps_impulses finds exactly 2 PPS impulses", len(ev) == 2,
        f"found {len(ev)}; ladder " + " ".join(f"{q['ratio']:g}x:{q['n']}" for q in lad))
    if len(ev) == 2:
        gp = ev[1]["t0_s"] - ev[0]["t0_s"]
        chk("their spacing is 500 ms", abs(gp - 0.5) < 1e-4, f"{gp*1e3:.3f} ms")
        chk("it reports how far above the comb they stand",
            ev[0]["over_comb_db"] is not None and ev[0]["over_comb_db"] > 6.0,
            f"{ev[0]['over_comb_db']:+.1f} dB")
        hot2, quiet2, _ = pick_segments(xc, rate2, ev, 1, 0.30, pad_ms=2.0)
        chk("a quiet segment exists once the PPS is only 2 impulses", quiet2 is not None)
        if quiet2:
            seg = np.abs(xc[quiet2[0]:quiet2[1]])
            chk("the quiet segment excludes both PPS impulses", seg.max() < thr,
                f"segment peak {seg.max():.4f} vs threshold {thr:.4f}")
    del xc

    # ---- 3. pick_segments ----------------------------------------------------------
    hot, quiet, err = pick_segments(x, rate, ev, nb, 0.20)
    chk("pick_segments returns a hot segment", hot is not None)
    chk("pick_segments returns a quiet segment", quiet is not None)
    if hot and quiet:
        chk("hot and quiet are the same length", (hot[1]-hot[0]) == (quiet[1]-quiet[0]))
        spans = [(int(e["t0_s"]*rate), int(e["t1_s"]*rate)) for e in ev]
        overlap = any(not (b <= quiet[0] or a >= quiet[1]) for a, b in spans)
        chk("the quiet segment contains no transient", not overlap)
        inhot = any(not (b <= hot[0] or a >= hot[1]) for a, b in spans)
        chk("the hot segment DOES contain a transient", inhot)

    # THE BRANCH THAT WOULD OTHERWISE NEVER RUN: transients so long that no quiet
    # segment of the requested length exists.  The script must say so, not return a
    # contaminated segment and call it quiet.
    z = x.copy()
    for t in (0.120, 0.620):
        i = int(t * rate)
        z[i:i + int(0.30 * rate)] += 0.3           # 300 ms transients -> gaps too short
    envz, nbz = envelope(z, rate)
    evz, _, _, hfz = find_events(envz, nbz, rate)
    hotz, quietz, _ = pick_segments(z, rate, evz, nbz, 0.40)
    chk("no quiet segment is reported when none exists", quietz is None,
        f"events {len(evz)} covering {hfz*100:.0f}% of the second")
    chk("find_events reports the hot fraction honestly when it is a majority",
        hfz > 0.40, f"hot_frac {hfz:.2f}")

    # and the length guard
    _, _, e3 = pick_segments(x, rate, ev, nb, 5.0)
    chk("pick_segments refuses a segment longer than the capture", e3 is not None)

    # ---- 4. split_of ---------------------------------------------------------------
    rows = [{"n": n, "dbfs": (-50.0 if n % 2 else -93.0), "db_over_floor": 99.0}
            for n in range(40, 60)]
    sp = split_of(rows)
    chk("split_of computes the odd-even split", abs(sp["split_db"] - 43.0) < 1e-9,
        f"{sp['split_db']:+.2f} dB")
    chk("split_of returns None with one parity missing",
        split_of([q for q in rows if q["n"] % 2]) is None)


    # ---- 5. segments_from_phase: gating by ABSOLUTE TIME ---------------------------
    rate3, n3 = 12_500_000.0, 12_500_000
    t0 = 1.62453635
    ph = [0.3305, 0.8305]
    hot3, quiet3, hits3, err3 = segments_from_phase(n3, rate3, t0, ph, 0.40, pad_s=0.025)
    chk("segments_from_phase finds the transient samples", len(hits3) == 2,
        f"hits {hits3}")
    chk("segments_from_phase returns a quiet segment", quiet3 is not None)
    chk("segments_from_phase returns a hot segment", hot3 is not None)
    if quiet3 and hits3:
        clear = all(not (quiet3[0] - int(0.025*rate3) < i < quiet3[1] + int(0.025*rate3))
                    for i in hits3)
        chk("the quiet segment clears every transient by the pad", clear,
            f"quiet {quiet3} vs hits {hits3}")
    if hot3 and hits3:
        chk("the hot segment contains a transient",
            any(hot3[0] <= i < hot3[1] for i in hits3), f"hot {hot3} vs hits {hits3}")
    # THE BRANCH THAT MUST FIRE: no absolute time means no gating, and it must say so
    # rather than silently gate on sample 0.
    _, _, _, e4 = segments_from_phase(n3, rate3, None, ph, 0.40)
    chk("it refuses to gate without absolute time", e4 is not None, str(e4))
    _, _, _, e5 = segments_from_phase(n3, rate3, t0, [], 0.40)
    chk("it refuses to gate without a measured phase", e5 is not None, str(e5))
    # and a segment so long that no PPS-free window exists (transients 500 ms apart)
    _, q6, _, e6 = segments_from_phase(n3, rate3, t0, ph, 0.60)
    chk("no quiet segment when the request exceeds the PPS-free gap", q6 is None,
        "transients are 500 ms apart so a 600 ms clean window cannot exist")

    print(f"\n  {'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
    return 1 if fails else 0


def pps_at_dc(addr, subdev, antenna, gains, rate=1e6, secs=2.0, peak_max=0.85):
    """PROVE the PPS and MEASURE the headroom at DC, one fresh device per gain.

    THIS MUST NOT BE DONE AT THE MEASUREMENT CENTRE FREQUENCY, and that is the single most
    expensive thing learned here.  At centre 6.25 MHz the captured samples carry only the EDGE
    content of the PPS; the flat top and the high-pass decay are 6.25 MHz out of band.  So a
    chain that is clipping 2.76% of its samples on the PPS hands back a DDC record whose own
    clip fraction reads 0.0000%.  MEASURED 2026-09-24 on this bench: LFRX gain 6, SDP0 through
    3 dB into the combiner -> 2.7619% of samples at full scale seen at DC, 0.0000% seen at
    6.25 MHz, same wiring, minutes apart.  The clip is upstream of the DDC and the DDC is an
    honest reporter of a signal that was already destroyed.  A headroom gate run at the
    measurement centre cannot see the thing it exists to catch.

    A FRESH DEVICE PER GAIN, because set_rx_gain did not take on the following capture: an
    earlier run printed gain 6.0 back from get_rx_gain while the comb read at the gain-0 level
    (ODD -71.17 where gain 6 gives -64.98).  The readback agreed with the request and disagreed
    with the data, which is the "computed then never reached" failure with a confirming print
    on top of it.  Re-creating the device is the same fix that cured the Cloud-IQ retune.
    """
    from x310cap import X310
    out = {}
    for g in gains:
        r = X310(addr=addr, rate=rate, freq=0.0, subdev_match=subdev, antenna=antenna,
                 clock_source="external", time_source="external")
        try:
            r.u.set_rx_gain(g, r.ch)
            gg = float(r.u.get_rx_gain(r.ch))
            x, rep = r.capture(int(secs * rate))
            if x is None:
                print(f"  gain {g:4.1f}  capture FAILED {rep.get('errors')}")
                out[g] = {"ok": False, "why": "capture failed"}
                continue
            a = np.abs(x)
            mx = float(a.max()); cf = float(np.mean(a > CLIP))
            nb = int(0.001 * rate)
            env = a[:(a.size // nb) * nb].reshape(-1, nb).mean(axis=1)
            pk = float(env.max())
            hot = env > 0.30 * pk
            feats, i = [], 0
            while i < hot.size:
                if hot[i]:
                    j = i
                    while j + 1 < hot.size and hot[j + 1]:
                        j += 1
                    feats.append((i, j)); i = j + 1
                else:
                    i += 1
            # DROP THE STREAM-START SETTLING TRANSIENT.  MEASURED: an extra feature appears
            # 175-278 ms before the first PPS, at a DIFFERENT offset on every run, and on one
            # run it landed inside the segment this script had labelled PPS-FREE -- raising
            # that segment's floor by 8.7 dB and inflating its delta from 246 to 336 ps.  A
            # control window is only a control if nothing else is in it, and the thing most
            # likely to be in it is the receiver's own settling, which no amount of care about
            # the PPS will exclude.  It is also why the count test below could not simply
            # demand 2*secs features.
            settle_s = 0.025
            all_feats = feats
            feats = [(i0, i1) for (i0, i1) in feats if i0 * 1e-3 >= settle_s]
            n_dropped = len(all_feats) - len(feats)

            # WHICH FEATURES LIE ON A 0.5 s LATTICE -- the PPS is identified by its PERIODICITY,
            # not by its count.  Counting alone cannot survive one extra feature from any
            # source; asking which features are mutually consistent with 500 ms spacing can.
            times = [i0 * 1e-3 for (i0, _) in feats]
            support, anchor = 0, None
            for t in times:
                k = sum(1 for u in times
                        if abs(((u - t) / 0.5) - round((u - t) / 0.5)) * 0.5 <= 0.005)
                if k > support:
                    support, anchor = k, t
            lattice = [t for t in times
                       if anchor is not None
                       and abs(((t - anchor) / 0.5) - round((t - anchor) / 0.5)) * 0.5 <= 0.005]
            gaps = [lattice[k+1] - lattice[k] for k in range(len(lattice) - 1)]
            n_expect = int(np.floor(2 * (secs - settle_s)))
            pps_ok = (len(lattice) >= n_expect and len(lattice) >= 2
                      and all(abs(gp - 0.5) <= 0.01 for gp in gaps))
            off_lattice = [t for t in times if t not in lattice]
            # Phases for gating: the PPS lattice PLUS anything off-lattice, because an
            # unexplained transient still has to be kept OUT of the control window. Gating
            # only on what you have identified leaves the thing you have not identified
            # inside the segment you are calling clean -- which is exactly how a stream-start
            # transient inflated a "PPS-free" delta from 246 to 336 ps.
            phases = sorted({round(((rep["t0_secs"] + t) % 1.0), 4)
                             for t in (lattice + off_lattice)}
                            ) if rep["t0_secs"] is not None else []
            hdr_ok = (mx <= peak_max and cf == 0.0)
            print(f"  gain {gg:4.1f}  max |x| {mx:.5f}  clip {cf*100:.4f}%  "
                  f"{len(lattice)} on a 0.5 s lattice of {len(feats)} transients "
                  f"({n_dropped} dropped as stream-start settling, "
                  f"{len(off_lattice)} off-lattice)  gaps "
                  f"{[f'{gp*1e3:.0f}' for gp in gaps][:4]} ms  "
                  f"{'PPS OK' if pps_ok else 'PPS NOT PROVEN'}  "
                  f"{'HEADROOM OK' if hdr_ok else 'TOO HOT'}")
            if phases:
                print(f"        transient phases {[f'{q*1e3:.2f}' for q in phases]} ms into "
                      f"the receiver's second")
            out[g] = {"ok": bool(pps_ok and hdr_ok), "pps_ok": bool(pps_ok),
                      "headroom_ok": bool(hdr_ok), "max_abs": mx, "clip_frac": cf,
                      "n_transients": len(feats), "n_on_lattice": len(lattice),
                      "n_dropped_settling": n_dropped, "off_lattice_s": off_lattice,
                      "gaps_s": gaps, "phases_s": phases,
                      "env_peak": pk, "t0_secs": rep["t0_secs"], "clean": rep["clean"]}
            del x, a
        finally:
            r.close()
    return out


def segments_from_phase(n, rate, t0_secs, phases_s, seg_s, pad_s=0.025):
    """HOT and QUIET segments chosen from ABSOLUTE TIME, not from the samples.

    The PPS is not separable by amplitude at 6.25 MHz -- measured, the comb's own impulses sit
    at the 99.9th percentile 0.303 and the record maximum is 0.384, a ratio of 1.27, so there
    is no second population to find and the count-versus-threshold ladder correctly returns
    nothing at every threshold.  But the X310 timestamps its samples, and it is the only
    receiver here that does, so the transient times are KNOWN from the phases measured at DC
    plus rep['t0_secs'].  Excluding a window the estimator cannot see is better than searching
    for one it cannot find.
    """
    if t0_secs is None or not phases_s:
        return None, None, [], "no absolute time or no measured phase"
    seg = int(seg_s * rate)
    if seg >= n:
        return None, None, [], "capture shorter than the requested segment"
    pad = int(pad_s * rate)
    hits = []
    for ph in phases_s:
        k0 = int(np.floor(t0_secs))
        for k in (k0 - 1, k0, k0 + 1, k0 + 2):
            t = k + ph
            i = int(round((t - t0_secs) * rate))
            if -pad < i < n + pad:
                hits.append(i)
    hits.sort()
    spans = [(i - pad, i + pad) for i in hits]
    hot = None
    if hits:
        c = hits[len(hits) // 2]
        s0 = min(max(0, c - seg // 2), n - seg)
        hot = (s0, s0 + seg)
    quiet = None
    step = max(1, seg // 40)
    skip = int(0.025 * rate)          # the receiver's own stream-start settling, as at DC
    for s0 in range(skip, n - seg + 1, step):
        if all(b <= s0 or a2 >= s0 + seg for a2, b in spans):
            quiet = (s0, s0 + seg)
            break
    return hot, quiet, hits, None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--subdev", default="LF")
    ap.add_argument("--antenna", default="A")
    ap.add_argument("--rate", type=float, default=12.5e6)
    ap.add_argument("--freq", type=float, default=6.25e6)
    ap.add_argument("--secs", type=float, default=1.0)
    ap.add_argument("--dc-rate", type=float, default=1e6)
    ap.add_argument("--dc-secs", type=float, default=2.0)
    ap.add_argument("--seg-secs", type=float, default=0.40)
    ap.add_argument("--comb", type=float, default=32000.0)
    ap.add_argument("--gains", default="0,6", help="gains to qualify at DC, then measure")
    ap.add_argument("--pad-comb-db", type=float, default=13.0, help="DECLARED, SDP1 -> port A")
    ap.add_argument("--pad-pps-db", type=float, default=3.0, help="DECLARED, SDP0 -> port B")
    ap.add_argument("--peak-max", type=float, default=0.85)
    ap.add_argument("--require-pps", action="store_true", default=True)
    ap.add_argument("--no-pps", dest="require_pps", action="store_false",
                    help="for the port-B OUT and FLOAT arms, where SDP0 is deliberately "
                         "not driving the combiner and its absence is the condition")
    ap.add_argument("--label", default="port B = SDP0 through the PPS pad")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="Phase 5 step 2 comb+PPS through the combiner")
    ap.add_argument("--json", default=None)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    if a.rate > RATE_CAP:
        raise SystemExit(f"refusing {a.rate/1e6:g} MS/s: capped at {RATE_CAP/1e6:g}; the recovery "
                         f"from the resulting link death is an ip link bounce, which silently "
                         f"kills ts2phc for every agent.")

    from radiolock import radio
    from x310cap import X310
    from wwvrun import null_stamp, read_sdp_pins

    gains = [float(g) for g in a.gains.split(",")]
    out = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "what": a.what,
           "label": a.label, "comb_hz": a.comb, "pad_comb_db_declared": a.pad_comb_db,
           "pad_pps_db_declared": a.pad_pps_db, "require_pps": a.require_pps,
           "dc": {}, "runs": []}

    with radio(a.who, a.what, device="usrp"), \
         radio(a.who, f"comb for: {a.what}", device="comb"):
        pins = read_sdp_pins()
        out["sdp_pins"] = pins
        need = ("SDP0", "SDP1") if a.require_pps else ("SDP1",)
        for q in need:
            if pins.get(q, "").split()[:1] != ["2"]:
                raise SystemExit(f"RULE 1: {q} is not PEROUT (pins {pins}).")
        stamp = null_stamp(a.comb, a.secs)
        out["comb_null"] = stamp
        print(f"  {a.label}")
        print(f"  comb {a.comb/1e3:g} kHz pad {a.pad_comb_db} dB -> port A;  PPS 1 Hz pad "
              f"{a.pad_pps_db} dB -> port B   (both DECLARED)")
        print(f"  adj {stamp.get('adj_ppm')} ppm  f_m {stamp.get('f_m_hz', float('nan')):.2f} Hz"
              f"  pins {pins}")

        print(f"\n=== STAGE 1: PPS and HEADROOM at DC ({a.dc_rate/1e6:g} MS/s, "
              f"{a.dc_secs:g} s, freq 0)")
        dc = pps_at_dc(a.addr, a.subdev, a.antenna, gains, a.dc_rate, a.dc_secs, a.peak_max)
        out["dc"] = {str(k): v for k, v in dc.items()}
        usable = [g for g in gains if dc.get(g, {}).get("headroom_ok")]
        if not usable:
            raise SystemExit("every gain clips at DC. Refusing to analyse: clipping generates "
                             "products that land ON the even harmonics, which is the quantity "
                             "being measured. More pad on SDP0 is needed.")
        if a.require_pps and not any(dc[g].get("pps_ok") for g in usable):
            raise SystemExit("the PPS is not proven from the RF at any usable gain: no pair of "
                             "transients 500 ms apart. Check that SDP0 really reaches port B "
                             "before interpreting anything as an interaction.")
        print(f"  usable gains (headroom at DC): {usable}")

        for g in usable:
            d = dc[g]
            print(f"\n=== STAGE 2: comb at gain {g} ({a.rate/1e6:g} MS/s, {a.secs:g} s, "
                  f"centre {a.freq/1e6:g} MHz)")
            r = X310(addr=a.addr, rate=a.rate, freq=a.freq, subdev_match=a.subdev,
                     antenna=a.antenna, clock_source="external", time_source="external")
            try:
                r.u.set_rx_gain(g, r.ch)
                c = r.conditions(); c["gain_db"] = float(r.u.get_rx_gain(r.ch))
                x, rep = r.capture(int(a.secs * r.rate))
                if x is None:
                    print(f"  capture FAILED {rep.get('errors')}")
                    continue
                ev, comb_ref, thr, ladder = find_pps_impulses(x, r.rate)
                print(f"  comb impulse reference (99.9th pct |x|) {comb_ref:.5f}, record max "
                      f"{float(np.abs(x).max()):.5f} -> ratio "
                      f"{float(np.abs(x).max())/comb_ref:.2f}")
                print("  count vs threshold: " + "  ".join(
                      f"{q['ratio']:g}x:{q['n']}" for q in ladder))
                print(f"  -> the PPS is {'separable' if thr else 'NOT separable'} by amplitude "
                      f"in this band; segments are gated by ABSOLUTE TIME instead")

                run = {"gain_db": c["gain_db"], "clean": rep["clean"], "t0_secs": rep["t0_secs"],
                       "comb_impulse_ref": comb_ref, "impulse_ladder": ladder,
                       "impulses_found": ev, "conditions": c, "analyses": []}
                run["analyses"].append(analyse(x, r.rate, c["freq_hz"], a.comb, "FULL capture"))

                hot, quiet, hits, err = segments_from_phase(
                    x.size, r.rate, rep["t0_secs"], d.get("phases_s", []), a.seg_secs)
                run["pps_sample_indices"] = hits
                if err:
                    print(f"  segments: {err}")
                else:
                    print(f"  PPS transients expected at samples {hits} "
                          f"(from the DC-measured phase and this capture's t0)")
                if hot:
                    run["analyses"].append(analyse(x[hot[0]:hot[1]], r.rate, c["freq_hz"],
                                                   a.comb, f"HOT {a.seg_secs:g}s (has a PPS)"))
                if quiet:
                    run["analyses"].append(analyse(x[quiet[0]:quiet[1]], r.rate, c["freq_hz"],
                                                   a.comb, f"QUIET {a.seg_secs:g}s (no PPS)"))
                if hot and quiet:
                    h = run["analyses"][-2]; q = run["analyses"][-1]
                    if h["split"] and q["split"]:
                        print(f"\n  CONTROL (a) WITHIN ONE CAPTURE, {a.seg_secs:g} s each, "
                              f"same gain, same wiring, same second:")
                        for k, nm in (("odd_median_dbfs", "ODD  "),
                                      ("even_median_dbfs", "EVEN "),
                                      ("split_db", "SPLIT")):
                            print(f"    {nm} has-PPS {h['split'][k]:+8.2f}  no-PPS "
                                  f"{q['split'][k]:+8.2f}   diff "
                                  f"{h['split'][k]-q['split'][k]:+.2f} dB")
                        if h["delta"] and q["delta"]:
                            print(f"    delta  has-PPS {h['delta']['delta_ps_median']:8.1f} ps  "
                                  f"no-PPS {q['delta']['delta_ps_median']:8.1f} ps")
                out["runs"].append(run)
                del x
            finally:
                r.close()

    if a.json:
        with open(a.json, "a") as fh:
            fh.write(json.dumps(out, default=str) + "\n")
        print(f"\n  appended to {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
