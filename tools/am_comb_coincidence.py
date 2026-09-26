#!/usr/bin/env python3
"""Does the comb manufacture the AM census's shared-offset families? Toggle it and find out.

THE CLAIM UNDER TEST. The 2026-09-20 AM census found 38 "carriers" of which 2 were real. Four
artefacts shared |offset| 739.97 Hz at sd 70.78-70.80 -- impossible for four transmitters -- and
all four sit at `f mod 32000 = 16000`, exactly MID-GRID. A second family, 710 and 570 kHz, shares
|offset| ~585 at mod 6000 / 26000, mirror positions about a comb line. The diagnosis was "the
comb", but the census ran the comb into an X310 BasicRX, so "a BasicRX spur" predicts the same
disappearance when the comb is removed. This separates them: arm the comb into an RTL-SDR, which
shares no hardware with BasicRX, and see if the families come back.

THREE PRE-REGISTERED TESTS, in decreasing order of how much I trust them.

 1. STRUCTURAL -- does the artefact exist at all, and is it ours?  Channels sharing
    `f mod 32000` share an offset far inside their own sd with the comb ON and not with it OFF.
    The TOGGLE is the validation: same code, same data path, same band, same minute.

 2. WINDOW-WIDTH -- and this one can kill BOTH sign models below.  The nearest comb line to the
    6000/26000 family is 6 kHz away, FAR OUTSIDE a +-1500 Hz search window.  An argmax cannot be
    dragged toward something it cannot see; leakage from that line rises monotonically across the
    whole window, so a leakage-pull argmax lands on the window EDGE, giving |offset| = W.  So:
      * |offset| tracks W            -> the number is set by the SEARCH, not by the signal, and
                                        585/740 are properties of the census's window width.
      * |offset| flat in W           -> there is a real feature at a fixed frequency, and the
                                        sign models are describing something.
    Re-analysing one capture at many W costs nothing.  SETTLED SYNTHETICALLY BEFORE THE RUN:
    an argmax over a window containing only noise has sd = W/sqrt(3) -- 890 Hz at W=1500,
    355 Hz even at W=600 (measured over 400 realisations).  The census sds are 38.6 and
    70.8 Hz, ~23x tighter, so the artefact is NOT a wandering argmax and NOT a window edge:
    there is a STABLE spectral feature sitting at a fixed offset, repeatable block to block.
    That is a real constraint neither sign model supplies, and it was fixed before any data.
    The two families' magnitudes also differ (585 vs 740), which one window edge cannot give.

 3. SIGN -- a crucial experiment between two ONE-parameter models, on channels nobody has
    measured.  The census sampled one diagonal of the parity x side square, so both models fit
    its two points exactly and are degenerate there:
      PARITY model  sign = floor parity.  (This is what the lead's predicted table actually is:
                    a multiplicative parity x side is CONSTANT across both census points, whose
                    signs are opposite, so it fits neither -- the side term is inert.)
      SIDE model    sign = which side of the nearest comb line the channel sits on.  (This is
                    the lead's stated MECHANISM, and it contradicts their own table.)
    They disagree on eight channels, none in the census:
      mod  6000, ODD  -- 550,  870, 1190, 1510   parity says +585, side says -585
      mod 26000, EVEN -- 730, 1050, 1370, 1690   parity says -585, side says +585
    890 kHz (mod 26000, odd) is the internal control: both models say +585, and the census called
    890 REAL on a 40 dB carrier.  If 890 goes artefact with the comb armed, the comb is capturing
    even strong carriers and every comparison here shifts.

WHY ONE TUNING.  fc = 1115 kHz at 2.4 MS/s spans 530-1700 kHz entire (+-585 kHz), so all 16
diagnostic channels are measured SIMULTANEOUSLY, same gain, same minute, same LO -- the census
retuned, and a retune between channels is a free variable this does not have.  1115 is off the
10 kHz raster so no channel sits on DC.

FRAME.  The comb sits on the RF grid, not the baseband grid.  With `fc mod 32000 != 0` the whole
family is displaced in baseband and a grid test run in baseband returns a confident ZERO -- Caleb
hit exactly that.  Every frequency here is RF, converted through the LO READBACK
(`rtlsdr_get_center_freq`) rather than the request.  The readback is integer Hz, so up to 0.5 Hz
of frame error is unreported; that is common-mode across all channels in a capture and cannot
move a sign.

ASYMMETRY, REGISTERED IN ADVANCE.  The census's own code is gone from disk; this re-implements
its search from prose.  A POSITIVE is strong.  A NEGATIVE is weak and must be reported as "not
reproduced by a re-implementation", never as "the comb is exonerated".
"""
import sys, os, time, argparse, json
import numpy as np
sys.path.insert(0, "/home/bob")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# Hardware imports are LAZY on purpose: the analysis and its positive control must be
# runnable on any host, so a search bug is found at a desk and not on the bench.

COMB = 32000.0
RASTER = 10000.0
WIDTHS = (400.0, 600.0, 800.0, 1100.0, 1500.0, 2000.0)   # test 2: the window sweep
MASK_HZ = 150.0          # the census's exclusion around comb lines and their PM sidebands
# How far a real carrier may sit from its nominal raster point in OUR frame. Dominated by
# receiver clock error: 3.59 ppm on BBG2 is 2.2 Hz at 620 kHz and 6.1 Hz at 1700 kHz, so
# 50 Hz covers every dongle we have with two orders of margin while staying far inside the
# 10 kHz channel raster -- it cannot reach a neighbouring station.
CARRIER_PULL_HZ = 50.0
PM_HZ = 4460.0           # SYSTIM tick sidebands, measured on this bench

# the diagnostic set: 8 discriminating corners + 890 control + 4 mid-grid + 2 census points
DIAG = {550:"6k/odd", 870:"6k/odd", 1190:"6k/odd", 1510:"6k/odd",
        730:"26k/even", 1050:"26k/even", 1370:"26k/even", 1690:"26k/even",
        890:"26k/odd CTRL", 710:"6k/even CENSUS", 570:"26k/odd CENSUS",
        560:"mid-grid", 720:"mid-grid", 880:"mid-grid", 1040:"mid-grid",
        1200:"mid-grid", 1360:"mid-grid", 1520:"mid-grid", 1680:"mid-grid"}


def predict(f_hz):
    """Both one-parameter models' predicted sign, for the pre-registration record."""
    fl = int(f_hz // COMB); m = f_hz - fl * COMB
    parity = +1 if fl % 2 else -1
    side = -1 if m < COMB / 2 else +1          # nearest line below -> pull negative
    return fl, m, parity, side


def channels(lo_hz, hi_hz):
    return [float(f) for f in np.arange(530e3, 1701e3, RASTER) if lo_hz < f < hi_hz]


def spectrum(x, rate):
    n = 1 << int(np.floor(np.log2(x.size)))
    x = np.asarray(x[:n], dtype=np.complex128)          # float32 collapse: force f64
    X = np.fft.fft(x * np.hanning(n))
    return (X.real**2 + X.imag**2), rate / n, n


def search(P, binhz, n, lo, f, width):
    """Census search at half-width `width`, census +-150 Hz mask, ALL IN RF.

    THE POSITIVE CONTROL TAUGHT ME WHAT THIS SEARCH ACTUALLY IS.  Handed a band with real
    carriers ON the raster and an artefact 585 Hz out, the argmax returns the CARRIER --
    offset ~0, sd 0.0, every channel.  So the census's 585 Hz offsets cannot have come from
    channels that had a transmitter on them: they are what the search returns when the
    window is EMPTY and only comb-derived structure is in it.  That reframes the whole
    census -- 36 of its 38 "carriers" are empty channels -- and it means carrier presence
    must be reported alongside the offset, or the two populations get pooled.  `carrier_db`
    is the power at the raster point over the window median; a real station is tens of dB.

    Returns (offset_hz, at_edge, frac_masked, carrier_db) or None."""
    bb = f - lo                                          # RF -> baseband via the READBACK lo
    k0 = int(round(bb / binhz))
    hw = max(int(width / binhz), 3)
    idx = np.arange(k0 - hw, k0 + hw + 1)
    rf = lo + idx * binhz                                # signed bins; no wrap at these offsets
    cand = P[idx % n].copy()
    d = np.abs(rf - np.round(rf / COMB) * COMB)
    masked = (d < MASK_HZ) | (np.abs(d - PM_HZ) < MASK_HZ) | (np.abs(d - (COMB - PM_HZ)) < MASK_HZ)
    cand[masked] = 0.0
    if not cand.any():
        return None
    m = int(np.argmax(cand))
    win = P[idx % n]
    # PEAK WITHIN +-CARRIER_PULL_HZ OF THE RASTER, NOT THE EXACT RASTER BIN.
    # The exact-bin version called WGN (49.5 dB) and WLS (40.2 dB) EMPTY on 2026-09-22: a
    # station's carrier does not land on its nominal frequency in OUR frame, because the
    # receiver's clock error displaces it a few Hz, and at these FFT lengths a few Hz is
    # several bins. Occupancy then had to be recovered from BEHAVIOUR (an offset of ~0 with
    # sd 0.0 means a carrier) instead of being read off the level that exists for the
    # purpose. Sampling one bin to answer "is anything here" fails whenever the thing is
    # allowed to move, which is always.
    near = np.abs(rf - f) <= CARRIER_PULL_HZ
    if not near.any():
        near = np.abs(rf - f) <= 3.0 * binhz
    kk = np.flatnonzero(near)
    k = int(kk[int(np.argmax(win[kk]))])
    med = np.median(win[win > 0]) if np.any(win > 0) else 1.0
    cdb = 10.0 * np.log10(max(win[k], 1e-30) / max(med, 1e-30))
    return (float(rf[m] - f), bool(m <= 1 or m >= cand.size - 2),
            float(masked.mean()), float(cdb))


def run(dev, serial, fc, gain, nblk, secs, rate, sdpout, arm, iqdir=None, iqn=2, tag=""):
    """Capture one phase.  `iqdir` saves the first `iqn` blocks' raw IQ.

    SAVE THE IQ.  This run could not test whether the artefact's offset is a fixed number of
    FFT BINS rather than a fixed frequency -- the hypothesis that would explain an sd matching
    to 1.6% across two receivers while the magnitude missed by 20% -- because answering it
    needs the same capture re-analysed at a second FFT length, and no IQ was kept.  Two blocks
    per phase is ~40 MB and removes a whole return trip to the bench."""
    import require_signals as RS
    from rtldirect import Rtl, serial_of, _lib
    idx = next(i for i in range(_lib.rtlsdr_get_device_count()) if serial_of(i) == serial)
    (RS.arm(dev, 1, 1, COMB, sdpout=sdpout) if arm else RS.off(dev, 1, 1, sdpout=sdpout))
    time.sleep(1.5)
    per = {}; lo_seen = None; combdb = []
    for b in range(nblk):
        RX = Rtl(index=idx, rate=rate, freq=fc, direct=2, gain=gain)
        try:
            x, rep = RX.capture(int(rate * secs)); lo = float(RX.freq)
        finally:
            RX.close()
        lo_seen = lo
        if iqdir and b < iqn:
            os.makedirs(iqdir, exist_ok=True)
            np.save(os.path.join(iqdir, f"{tag}_b{b}_lo{int(lo)}_r{int(rate)}.npy"),
                    x.astype(np.complex64))
        combdb.append(float(RS.comb_grid_db(x, rate, COMB)))
        P, binhz, n = spectrum(x, rate)
        for f in channels(lo - 1.0e6, lo + 1.0e6):
            for w in WIDTHS:
                r = search(P, binhz, n, lo, f, w)
                if r:
                    per.setdefault((f, w), []).append(r)
    return per, lo_seen, combdb


def summarise(per):
    out = {}
    for (f, w), v in per.items():
        if len(v) < 4:
            continue
        offs = np.array([a for a, _, _, _ in v])
        out[f"{int(f)}|{int(w)}"] = dict(
            med=float(np.median(offs)), sd=float(np.std(offs)), n=len(offs),
            edge=float(np.mean([e for _, e, _, _ in v])),
            masked=float(np.mean([m for _, _, m, _ in v])),
            carrier_db=float(np.median([c for *_, c in v])))
    return out




# ---------------------------------------------------------------------------
# POSITIVE CONTROL.  My own registration calls a negative result WEAK; without a
# demonstration that this search can see the thing it is looking for, a negative is
# not weak but MEANINGLESS.  So: synthesise a band that already contains the artefact,
# at a known offset with a known sign, and require the search to recover it.  Also
# synthesise the band WITHOUT it and require the search not to invent one.
#
# The synthesis is built in RF and downconverted by an LO that is deliberately NOT a
# multiple of 32 kHz (fc mod 32000 = 29000, the exact value Caleb hit), so a baseband
# frame error would show up here as a failure rather than at 01:15 as a confident zero.
# ---------------------------------------------------------------------------
def _band(n, rate, lo, artefact_hz=None, model="side", seed=0, comb=True):
    """Synthesise the band the census actually saw: a FEW real stations on the raster, the
    diagnostic channels EMPTY, and (optionally) a stable artefact sitting `artefact_hz` off
    each empty diagnostic channel with the sign `model` predicts."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / rate
    x = np.zeros(n, dtype=np.complex128)
    real = {780, 1000, 1160, 1300}                      # a few genuine stations, on-raster
    for f in channels(lo - 1.0e6, lo + 1.0e6):
        khz = int(round(f / 1000))
        if khz in real:
            x += 30.0 * np.exp(2j * np.pi * (f - lo) * t + 2j * np.pi * rng.random())
            continue
        if artefact_hz is not None and khz in DIAG:
            fl, m, par, side = predict(f)
            if m in (6000.0, 26000.0):
                s_ = side if model == "side" else par
                af = f + s_ * artefact_hz
                x += 4.0 * np.exp(2j * np.pi * (af - lo) * t + 2j * np.pi * rng.random())
    if comb:
        for k in range(int((lo - 1.2e6) // COMB), int((lo + 1.2e6) // COMB) + 1):
            fl = k * COMB
            if abs(fl - lo) < 1.1e6:
                x += 30.0 * np.exp(2j * np.pi * (fl - lo) * t)
    return x + 1.0 * (rng.standard_normal(n) + 1j * rng.standard_normal(n))


def _corners():
    return [f for f in sorted(DIAG) if predict(f * 1000.0)[1] in (6000.0, 26000.0)]


def _sweep(n, rate, lo, nblk, **kw):
    per = {}
    for b in range(nblk):
        x = _band(n, rate, lo, seed=b, **kw)
        P, binhz, nn = spectrum(x, rate)
        for f in [c * 1000.0 for c in _corners()]:
            for w in WIDTHS:
                r = search(P, binhz, nn, lo, f, w)
                if r:
                    per.setdefault((f, w), []).append(r)
    return summarise(per)


def _selftest():
    rate, lo, truth = 2.4e6, 1115000.0, 585.0
    n = 1 << 20
    assert lo % COMB != 0, "LO must sit OFF the comb grid or this cannot test the frame"
    print(f"lo {lo:.0f} Hz, lo mod 32000 = {lo % COMB:.0f} -- off-grid, so a baseband frame "
          f"error fails HERE\n")

    for model in ("side", "parity"):
        S = _sweep(n, rate, lo, 5, artefact_hz=truth, model=model)
        ok = bad = 0
        for f in _corners():
            fl, m, par, side = predict(f * 1000.0)
            want = (side if model == "side" else par) * truth
            got = S.get(f"{f*1000}|1500")
            if got and abs(got["med"] - want) < 25.0 and got["sd"] < 25.0:
                ok += 1
            else:
                bad += 1
                print(f"    MISS {f} kHz want {want:+.0f} got "
                      + (f"{got['med']:+.1f} sd {got['sd']:.1f}" if got else "(none)"))
        print(f"  model={model:6s}: recovered {ok}/{ok+bad} injected artefacts at W=1500")
        assert bad == 0, "the search cannot see an artefact it was handed -- fix before running"

        f0 = _corners()[-1] * 1000
        sw = [S[f"{f0}|{int(w)}"]["med"] for w in WIDTHS
              if f"{f0}|{int(w)}" in S and w > truth]
        print(f"  model={model:6s}: {f0/1000:.0f} kHz across W>{truth:.0f} -> "
              f"{['%+.0f' % v for v in sw]}  spread {max(sw)-min(sw):.1f} Hz")
        assert max(sw) - min(sw) < 25.0, "a real feature must NOT track the window edge"

    S = _sweep(n, rate, lo, 5, artefact_hz=None)
    sds = [v["sd"] for k, v in S.items() if k.endswith("|1500")]
    tight = [k for k, v in S.items()
             if k.endswith("|1500") and v["sd"] < 150.0 and abs(v["med"]) > 200.0]
    print(f"\n  comb on, NO artefact injected: median sd over {len(sds)} corners "
          f"{np.median(sds):.0f} Hz (a noise argmax gives ~{1500/np.sqrt(3):.0f})")
    print(f"  corners faking a tight offset: {len(tight)}")
    assert np.median(sds) > 200.0, "the search is manufacturing structure from a bare comb"
    assert len(tight) <= 1, f"bare comb faked {len(tight)} tight offsets"

    S = _sweep(n, rate, lo, 5, artefact_hz=truth, model="side")  # >=4: summarise() floor
    cd = [S[f"{f*1000}|1500"]["carrier_db"] for f in _corners() if f"{f*1000}|1500" in S]
    print(f"  carrier_db on EMPTY diagnostic channels: median {np.median(cd):+.1f} dB "
          f"(a real station reads tens of dB; this separates the two populations)")

    print("\nSELFTEST PASSED -- the search recovers a real artefact with the right sign,")
    print("does not invent one from a bare comb, is flat in window width, and reports")
    print("carrier presence so empty and occupied channels are never pooled.")


def report(path):
    """Verdict against the pre-registration.  WRITTEN BEFORE THE DATA EXISTS, on purpose: the
    cut points and the comparisons are fixed here so they cannot be chosen after seeing which
    ones flatter a model."""
    R = json.load(open(path))
    M = R.get("_meta", {})
    print(f"=== {path} ===")
    print(f"fc {M.get('fc',0)/1e3:.0f} kHz  gain {M.get('gain')}  {M.get('blocks')} blocks "
          f"x {M.get('secs')} s per phase\n")

    # --- frame + toggle proof: without this, nothing below means anything -------------
    los = {k: R[k] for k in R if k.endswith("_lo")}
    print("FRAME + TOGGLE")
    for k in ("OFF1", "ON", "OFF2"):
        lo = R.get(k + "_lo"); cd = R.get(k + "_combdb")
        if lo is None:
            continue
        print(f"  {k:5s} lo {lo:.1f} Hz (mod 32000 = {lo % COMB:.0f})   "
              f"comb on-vs-mid {cd[0]:+6.2f} dB  sd {cd[1]:.2f}")
    if len(set(round(v) for v in los.values())) > 1:
        print("  *** LO MOVED BETWEEN PHASES -- offsets are not comparable ***")
    on, o1, o2 = (R.get(k + "_combdb", [None])[0] for k in ("ON", "OFF1", "OFF2"))
    if None not in (on, o1, o2):
        d = on - max(o1, o2)
        print(f"  comb delta ON - OFF = {d:+.2f} dB;  OFF bracket |OFF1-OFF2| = "
              f"{abs(o1-o2):.2f} dB")
        if d < 6.0:
            print("  *** THE COMB WAS NOT PROVED PRESENT. Everything below is void. ***")
        if abs(o1 - o2) > 3.0:
            print("  *** OFF readings disagree -- something other than the comb moved. ***")

    def get(tag, f, w):
        return R.get(tag, {}).get(f"{int(f*1000)}|{int(w)}")

    # --- occupancy: the census pooled these two populations --------------------------
    print("\nOCCUPANCY (carrier_db at the raster point, comb ON, W=1500)")
    occ = {}
    for f in sorted(DIAG):
        g = get("ON", f, 1500)
        if not g:
            continue
        occ[f] = g["carrier_db"] >= 10.0
        print(f"  {f:5d} kHz {DIAG[f]:16s} carrier {g['carrier_db']:+6.1f} dB  "
              f"{'OCCUPIED -- sign reading VOID' if occ[f] else 'empty'}")

    # --- TEST 2 first: it can void both sign models ----------------------------------
    print("\nTEST 2  WINDOW SWEEP (empty corners only; a real feature is FLAT in W)")
    for f in _corners():
        if occ.get(f, True):
            continue
        row = [(w, get("ON", f, w)) for w in WIDTHS]
        row = [(w, g["med"]) for w, g in row if g]
        if len(row) < 3:
            continue
        big = [v for w, v in row if w > 700]
        flat = (max(big) - min(big)) < 50.0 if len(big) > 1 else None
        print(f"  {f:5d} kHz  " + "  ".join(f"{int(w)}:{v:+7.1f}" for w, v in row)
              + f"   {'FLAT' if flat else 'TRACKS W' if flat is False else ''}")

    # --- TEST 1 structural, then TEST 3 sign -----------------------------------------
    print("\nTEST 1/3  OFFSET AND SIGN AT W=1500 (empty corners only)")
    print(f"  {'chan':>6} {'class':>10} {'comb OFF':>18} {'comb ON':>18}  parity side  agrees")
    # Only the corners where the models DISAGREE are evidence. On 570/710/890 both predict
    # the same sign, so a match there confirms an artefact is present but chooses no model --
    # counting it for whichever branch is tested first would invent a majority.
    tally = {"parity": 0, "side": 0, "neither": 0}
    agree_ok = agree_n = 0
    for f in _corners():
        if occ.get(f, True):
            continue
        fl, m, par, side = predict(f * 1000.0)
        a, b = get("OFF1", f, 1500), get("ON", f, 1500)
        if not (a and b):
            continue
        cls = f"{int(m/1000)}k/{'odd' if fl % 2 else 'even'}"
        sgn = np.sign(b["med"])
        tight = b["sd"] < 150.0 and abs(b["med"]) > 200.0
        if not tight:
            who = "-"
        elif par == side:                       # models agree here: consistency check only
            agree_n += 1
            agree_ok += int(sgn == par)
            who = "consistent" if sgn == par else "BOTH WRONG"
        else:
            who = "parity" if sgn == par else "side" if sgn == side else "neither"
            tally[who] += 1
        print(f"  {f:5d}k {cls:>10} {a['med']:+9.1f}+-{a['sd']:<6.1f} "
              f"{b['med']:+9.1f}+-{b['sd']:<6.1f}  {par:+d}    {side:+d}   {who}")
    n_ev = tally["parity"] + tally["side"]
    print(f"\n  DISCRIMINATING corners (models predict opposite signs): "
          f"parity {tally['parity']}, side {tally['side']}")
    print(f"  AGREEING corners (both models same sign -- confirms an artefact, chooses no "
          f"model): {agree_ok}/{agree_n} consistent")
    if n_ev:
        w = "side" if tally["side"] > tally["parity"] else \
            "parity" if tally["parity"] > tally["side"] else "neither"
        print(f"  -> {w} wins {max(tally['parity'], tally['side'])} of {n_ev}"
              if w != "neither" else "  -> split; no winner")
    n_ev = n_ev + tally["neither"] + agree_n
    if n_ev == 0:
        print("\n  NO TIGHT OFFSETS ON ANY EMPTY CORNER -> the census families did NOT")
        print("  reproduce. Per the pre-registration this is a WEAK negative: the census's")
        print("  own code is gone and this is a re-implementation. It does NOT exonerate")
        print("  the comb, and it must not be written up as though it did.")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest(); sys.exit(0)
    if "--report" in sys.argv:
        report(sys.argv[sys.argv.index("--report") + 1]); sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default="BBG0")
    ap.add_argument("--fc", type=float, default=1115e3)
    ap.add_argument("--gain", type=float, default=40.2)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--blocks", type=int, default=24)
    ap.add_argument("--secs", type=float, default=2.0)
    ap.add_argument("--ptp-dev", dest="dev", default="/dev/ptp0")
    ap.add_argument("--leave", choices=("on", "off"), default="on", help="comb state on exit")
    ap.add_argument("--iqdir", default=None, help="save the first --iqn blocks of each phase")
    ap.add_argument("--iqn", type=int, default=2)
    ap.add_argument("--out", default="/home/bob/am_comb_coincidence.json")
    A = ap.parse_args()
    import require_signals as RS
    from radiolock import radio as _radio
    sd_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdpout.py")

    print("PRE-REGISTERED sign predictions (written before the capture):")
    for f in sorted(DIAG):
        fl, m, par, side = predict(f * 1000.0)
        tag = DIAG[f]
        if m in (6000.0, 26000.0):
            print(f"  {f:5d} kHz {tag:16s} floor {fl:3d} mod {int(m):6d}  "
                  f"parity:{par:+d}585  side:{side:+d}585  "
                  f"{'<-- DISCRIMINATES' if par != side else 'agree'}")
        else:
            print(f"  {f:5d} kHz {tag:16s} floor {fl:3d} mod {int(m):6d}  (mid-grid)")

    # TWO locks. The receiver lock protects the dongle; the comb lock protects EVERYONE
    # ELSE'S capture from me arming SDP1, which injects into the shared splitter. Holding
    # only the dongle would let me silently put 71 comb lines into a neighbouring
    # "comb-free" run with no error raised anywhere.
    with _radio("bbgresearch-survey-11", "AM comb-coincidence test: toggling SDP1",
                device="comb"), \
         _radio("bbgresearch-survey-11", "AM comb-coincidence test, SDP1 toggled",
                resource=f"rtl={A.serial}"):
        t0 = time.time(); print(f"\n  WINDOW OPEN  {t0:.3f}", flush=True)
        res = {}
        try:
            for tag, arm in (("OFF1", False), ("ON", True), ("OFF2", False)):
                per, lo, cdb = run(A.dev, A.serial, A.fc, A.gain, A.blocks, A.secs,
                                   A.rate, sd_, arm, iqdir=A.iqdir, iqn=A.iqn, tag=tag)
                res[tag] = summarise(per)
                res[tag + "_lo"] = lo
                res[tag + "_combdb"] = [float(np.median(cdb)), float(np.std(cdb))]
                print(f"  {tag:5s} lo readback {lo:.1f} Hz   comb on-vs-mid "
                      f"{np.median(cdb):+6.2f} dB   ({len(res[tag])} channel-widths)", flush=True)
        finally:
            (RS.arm(A.dev, 1, 1, COMB, sdpout=sd_) if A.leave == "on"
             else RS.off(A.dev, 1, 1, sdpout=sd_))
            t1 = time.time()
            print(f"  WINDOW CLOSE {t1:.3f}  ({t1-t0:.0f} s) -- SDP1 toggled in this span; "
                  f"left {A.leave}", flush=True)
        res["_meta"] = dict(fc=A.fc, gain=A.gain, rate=A.rate, blocks=A.blocks, secs=A.secs,
                            widths=list(WIDTHS), mask_hz=MASK_HZ, pm_hz=PM_HZ, comb=COMB)
        json.dump(res, open(A.out, "w"), indent=1)
        print(f"  wrote {A.out}")
