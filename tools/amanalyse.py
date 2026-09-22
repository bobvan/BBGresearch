#!/usr/bin/env python3
"""amanalyse -- carrier count vs time from an amsunset run, by temporal stability.

Reads the JSONL amsunset writes and answers one question: HOW MANY REAL CARRIERS ARE
UP, as a function of time through the sunset transition.

REAL VS ARTEFACT IS DECIDED BY STABILITY ACROSS BLOCKS, NEVER BY A PER-BLOCK SNR.
The census measured real 0.022-0.044 Hz against artefact 38.6-636.8 Hz -- 884x with no
overlap -- and concluded the 5 Hz bar was "not a tuned parameter" because any value from
~1 to ~30 Hz gave the same answer.

  *** THAT PROPERTY DOES NOT HOLD ON THIS RUN, AND THE BAR MUST NOT BE QUOTED BARE. ***

  Measured here on the first 22 blocks: 33 slots live INSIDE the 1-30 Hz decade where
  the census had ZERO, and the count runs 62 -> 95 across it:

      sd <= 0.1 Hz -> 55      sd <= 3 Hz -> 72      sd <= 10 Hz -> 87
      sd <= 1.0 Hz -> 62      sd <= 5 Hz -> 78      sd <= 30 Hz -> 95

  The gap was empty in the census because its artefacts were COMB LINES -- one
  deterministic contaminant with a large characteristic wander. With the comb off the
  artefact population is weak carriers and noise peaks, which form a CONTINUUM. So the
  absolute count is threshold-dependent by ~53%.

  WHAT RESCUES THE RUN: a threshold bias that is constant in time CANCELS IN THE CHANGE.
  The observable is therefore the ONSET and the DELTA, reported at several thresholds,
  and the onset time must be threshold-invariant for the same reason it must be
  window-invariant. Both are the same check: slide the knob and watch the estimate.
(The run records every slot's offset including the failures, because the artefact's
WANDER is the discriminator; a per-block SNR gate passed 118 of 118 slots.)

WINDOWS SLIDE ONE BLOCK AT A TIME.  A carrier that appears mid-window is absent for
part of it, so its sd explodes and it fails until it has been up for a full window.
Disjoint windows therefore quantise every onset to a window boundary, blurring the one
feature the run exists to time.

  *** AND EACH WINDOW IS TIMESTAMPED BY ITS FIRST BLOCK, NOT ITS LAST. ***

  This is load-bearing for the multi-window check below.  A carrier truly present from
  block T first has a fully-clean window at [T, T+n-1].  Timestamp that by its END and
  the reported onset is T+n-1 -- a lag that GROWS WITH n, by construction: 0.8 min at
  n=6 but 16.5 min at n=100.  The four window lengths would then disagree about the
  onset time even for a perfectly real transition, and the disagreement would be read
  as evidence of windowing.  Timestamping by the window's START cancels the lag exactly
  and makes the comparison mean what it is supposed to mean.

THE MULTI-WINDOW CHECK IS THE DISCRIMINATOR, NOT A ROBUSTNESS GESTURE (Survey):
  onset the same at every window length  -> real, and the short window is safe to quote
  onset moves with window length         -> you are seeing the windowing, not the sky

DOPPLER DOES NOT REJECT WHAT WE ARE HUNTING.  A reflection height moving 30 km in 30
min is 16.7 m/s, i.e. 0.056 Hz at 1 MHz -- comparable to a real carrier's own 0.022-
0.044 Hz sd and ~100x under the 5 Hz bar.  A genuine skywave carrier stays classified
as real while its path is moving.

THE CONTROL IS 720 AND 890 kHz.  Both are local Chicago groundwave and were the only
two real carriers in the daytime census.  They must persist throughout and NOT show the
onset.  If the local pair degrades in step with everything else, the run measured the
receiver, not the ionosphere.
"""
import argparse, json, sys
from collections import defaultdict
import numpy as np

CONTROL = (720000, 890000)
SD_MAX = 5.0


def load(path):
    blocks = []
    for line in open(path):
        line = line.strip()
        if line:
            blocks.append(json.loads(line))
    blocks.sort(key=lambda b: b["t"])
    return blocks


NOMINAL_PINS = {"SDP0": "2 0", "SDP1": "0 0"}


def count_vs_time(blocks, n, sd_max=SD_MAX):
    """Sliding windows of n blocks; each reported at the time of its FIRST block.

    BLOCKS WHOSE PIN STATE IS OFF-NOMINAL ARE FORCED TO NaN, which makes every window
    containing one fail rather than average it in.  This is the entire purpose of
    logging the pin state per block, and omitting it produced a spurious result on the
    first real run: three contaminated blocks near 23:06-23:10 UTC dragged the n=100
    count to 7-8, and when the sliding window finally cleared them the count "rose" to
    39.  That reads exactly like a sunset onset and is nothing but our own comb tests
    leaving the window.  A condition column that is recorded but not APPLIED is worse
    than none, because it looks like diligence.
    """
    slots = sorted({int(k) for b in blocks for k in b["offsets"]})

    def ok(b):
        return all(b.get("pins", {}).get(k) == v for k, v in NOMINAL_PINS.items())

    series = {s: np.array([b["offsets"].get(str(s), np.nan) if ok(b) else np.nan
                           for b in blocks], float)
              for s in slots}
    out = []
    for a in range(0, len(blocks) - n + 1):
        kept = []
        for s in slots:
            w = series[s][a:a + n]
            if np.isnan(w).any():
                continue
            if float(np.std(w)) <= sd_max:
                kept.append(s)
        out.append((blocks[a]["t"], blocks[a]["utc"], kept))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--windows", default="6,12,30,100")
    ap.add_argument("--sd-max", type=float, default=SD_MAX)
    ap.add_argument("--sd-sweep", default="0.1,1,5,30",
                    help="report the count at each of these bars; the ONSET must not move")
    ap.add_argument("--rows", type=int, default=14)
    a = ap.parse_args()

    blocks = load(a.path)
    if not blocks:
        sys.exit("no blocks")
    dirty = [b for b in blocks if not b.get("clean", True)]
    armed = {b["pins"].get("SDP1", "?") for b in blocks if "pins" in b}
    print(f"{len(blocks)} blocks  {blocks[0]['utc']} -> {blocks[-1]['utc']}")
    offnom = [b for b in blocks
              if not all(b.get("pins", {}).get(k) == v for k, v in NOMINAL_PINS.items())]
    print(f"  not-clean blocks: {len(dirty)}   SDP1 states seen: {armed or '(none logged)'}")
    print(f"  OFF-NOMINAL pin state: {len(offnom)} blocks, excluded (every window "
          f"containing one fails)"
          + ("".join(f"\n    {b['utc']} SDP0={b['pins']['SDP0']} SDP1={b['pins']['SDP1']}"
                     for b in offnom) if offnom else ""))
    if armed - {"0 0"}:
        print("  ** SDP1 WAS ARMED IN SOME BLOCKS -- the comb contaminant returned mid-run **")

    ns = [int(x) for x in a.windows.split(",") if int(x) <= len(blocks)]
    print(f"\nCARRIER COUNT vs TIME, sliding windows, each at its FIRST block's time")
    print(f"  (sd <= {a.sd_max} Hz; the 5 Hz bar sits in the empty decade between "
          f"real 0.022-0.044 and artefact 38.6-636.8)\n")

    tracks = {}
    for n in ns:
        tracks[n] = count_vs_time(blocks, n, a.sd_max)

    hdr = "  " + "time (UTC)".ljust(11) + "".join(f"  n={n:<4d}" for n in ns)
    print(hdr); print("  " + "-" * (len(hdr) - 2))
    ref = tracks[ns[0]]
    step = max(1, len(ref) // a.rows)
    for i in range(0, len(ref), step):
        t = ref[i][0]
        row = f"  {ref[i][1][11:19]:<11}"
        for n in ns:
            tr = tracks[n]
            j = min(range(len(tr)), key=lambda k: abs(tr[k][0] - t))
            row += f"  {len(tr[j][2]):<6d}"
        print(row)

    print(f"\nCONTROL -- 720 and 890 kHz are local groundwave and must NOT show the onset")
    for s in CONTROL:
        tr = tracks[ns[0]]
        present = [s in k for _, _, k in tr]
        frac = 100.0 * sum(present) / max(len(present), 1)
        print(f"  {s/1000:.0f} kHz: passes in {frac:5.1f}% of windows"
              + ("   <- persistent, good control" if frac > 90 else
                 "   ** does NOT persist -- suspect the receiver, not the sky **"))

    print(f"\nONSET -- first time each window length sees more than its own opening count")
    for n in ns:
        tr = tracks[n]
        base = len(tr[0][2])
        hit = next((r for r in tr if len(r[2]) > base + 2), None)
        print(f"  n={n:<4d} opens at {base:3d} carriers"
              + (f", first exceeds base+2 at {hit[1][11:19]} UTC" if hit else
                 ", never exceeds base+2"))
    print("\n  Same onset at every n -> real.  Onset moving with n -> windowing, not sky.")

    thrs = [float(x) for x in a.sd_sweep.split(",")]
    n0 = ns[0]
    print(f"\nTHRESHOLD SENSITIVITY at n={n0} -- the bar is NOT in an empty decade here,")
    print(f"  so the absolute count is threshold-dependent and only the CHANGE is safe.")
    print(f"  {'sd bar':>8}  {'open':>6}  {'close':>6}  {'delta':>6}   onset")
    for thr in thrs:
        tr = count_vs_time(blocks, n0, thr)
        base, last = len(tr[0][2]), len(tr[-1][2])
        hit = next((r for r in tr if len(r[2]) > base + 2), None)
        print(f"  {thr:8.1f}  {base:6d}  {last:6d}  {last-base:+6d}   "
              + (hit[1][11:19] + " UTC" if hit else "none"))
    print("\n  Onset time steady across bars -> the transition is real.")
    print("  Onset moving with the bar -> you are timing the threshold, not the sky.")


if __name__ == "__main__":
    main()
