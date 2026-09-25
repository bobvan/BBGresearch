#!/usr/bin/env python3
"""HF time-station availability and carrier stability, on the RSPduo, band by band.

WHY TONIGHT AND WHY THIS ORDER. Darkness is the perishable resource -- HF skywave is a
night-only observable -- so WWV and CHU come first and NOAA, available 24/7, comes last and is
the tail to drop rather than the head. Bands are visited in a REPEATING CYCLE so every band is
sampled across the whole session; a sequential sweep confounds band against time, which is the
trap that made an earlier comb sweep unreadable.

WHAT IS MEASURED, per visit: carrier SNR over the local spectral floor, carrier frequency
offset, and ADC peak. Availability is then a duty-cycle statistic over the session and stability
is the scatter of the offset -- the two axes this survey ranks on. HF carriers are AMPLITUDE
modulated so the carrier survives by construction; what limits these is propagation.

⚠ COMB PLACEMENT. The comb spoils +-16 kHz around every line via PM sidebands at +-k*4457.1 Hz.
Checked per band against the ACTUAL +-400 Hz window, not a round number: WWV 20 MHz is EXACTLY
comb harmonic 625 and CHU 14.67 sits 172 Hz from a k=-4 sideband, so both are void with the comb
armed. `--comb-off` disarms SDP1 for the run and restores it in a `finally`.

⚠ RSPduo TRAPS, all measured:
  * GAIN IS A REDUCTION -- larger ifgr means LESS signal. Valid range ~20-59; above that the API
    returns OutOfRange.
  * ONE internal compression limit spans bands, so a hot low band costs headroom on every other.
    Gain is therefore calibrated PER BAND: at a single IFGR 52, WWV2.5 sat at ADC 0.65 while
    CHU7.85 sat at 0.15 -- three bands over the 0.4 guidance and four wasting the converter.
  * NO hardware timestamps. Fine: every quantity here is relative.
  * TUNE OFF THE STATION -- the DC offset lands at the tune frequency.

⚠ AND THE CALIBRATION LOOP HAS A TRAP THAT BIT ME. Because gain is a reduction, scanning from
high IFGR downward makes the signal RISE, so an early `break` on "below target" fires on the
FIRST step and keeps the quietest setting. No early exit: scan the grid and pick.
"""
import sys, os, json, time, argparse, math, glob
import numpy as np

sys.path.insert(0, "/home/bob")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

COMB, FM_PM = 32000.0, 4457.1
WINDOW_HZ = 400.0
ADC_TARGET, ADC_CEIL = 0.30, 0.40
CAL_TRIALS = {}   # per-band calibration trials, written into the run header (see calibrate)

# BLANK OFFSETS -- the control this survey did not have. Every one of the eight tunes sits on a
# real station frequency, so nothing ever measured what `carrier()` returns where no carrier is
# expected. Worse, and structurally: the floor is the median of an annulus from +-1500 to
# +-12000 Hz, so IT NEVER SAMPLES INSIDE THE +-400 Hz SEARCH WINDOW. A spur inside the window is
# found by the argmax AND excluded from the floor, counted twice in the same direction -- an SNR
# that RISES as the interference gets worse. WWV 20 read 48.02 dB that way.
#
# Offsets are checked against every grid on this bench: the 5 kHz HF broadcast raster, the
# 32 kHz PEROUT and the 64 kHz line spacing it actually produces. 449300 was rejected for
# sitting 0.02 of a step from the 64 kHz grid.
#
# ⚠ THE GRID CHECK IS NECESSARY, NOT SUFFICIENT (Caleb, 2026-09-24): an off-air blank must also
# miss things that have NO grid -- the receiver's LO-offset spur family, the fixed +300.664 kHz
# dongle spur, and images of strong in-band carriers. Those move with the TUNE, so an offset
# clear at one band can be occupied at the next. Hence FOUR offsets, and RECORD ALL FOUR rather
# than only their median: if they disagree by more than a few dB at some band, that band's blank
# is saying something the median would hide.
BLANK_OFFSETS_HZ = (137300.0, 211700.0, 283900.0, 367100.0)

STATIONS = [
    ("WWV2.5",    2.500e6), ("CHU3.33",  3.330e6), ("WWV5",     5.000e6),
    ("CHU7.85",   7.850e6), ("WWV10",   10.000e6), ("CHU14.67", 14.670e6),
    ("WWV15",    15.000e6), ("WWV20",   20.000e6),
]
NOAA = [("NOAA162.400", 162.400e6), ("NOAA162.425", 162.425e6),
        ("NOAA162.475", 162.475e6), ("NOAA162.525", 162.525e6), ("NOAA162.550", 162.550e6)]


def comb_clearance(f_hz, comb=COMB, fm=FM_PM, orders=4):
    n = round(f_hz / comb)
    best = 1e12
    for i in (-1, 0, 1):
        line = (n + i) * comb
        for k in range(-orders, orders + 1):
            best = min(best, abs(f_hz - (line + k * fm)))
    return best


def carrier(x, rate, f_bb, halfwidth=WINDOW_HZ, guard=(1500.0, 12000.0)):
    n = 1 << int(np.floor(np.log2(x.size)))
    X = np.fft.fft(np.asarray(x[:n], dtype=np.complex128) * np.hanning(n))
    P = X.real ** 2 + X.imag ** 2
    binhz = rate / n
    k0 = int(round(f_bb / binhz))
    hw = max(int(halfwidth / binhz), 3)
    g0, g1 = int(guard[0] / binhz), int(guard[1] / binhz)
    sig = P[(np.arange(k0 - hw, k0 + hw + 1)) % n]
    ann = np.concatenate([P[(np.arange(k0 - g1, k0 - g0)) % n],
                          P[(np.arange(k0 + g0, k0 + g1)) % n]])
    fl = float(np.median(ann))
    m = int(np.argmax(sig))
    if 0 < m < sig.size - 1 and sig[m] > 0:
        a = math.log(sig[m - 1] + 1e-30)
        b = math.log(sig[m] + 1e-30)
        c = math.log(sig[m + 1] + 1e-30)
        d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0.0
    else:
        d = 0.0
    return (10 * math.log10(float(sig.max()) / max(fl, 1e-30)),
            (m - hw + float(np.clip(d, -1, 1))) * binhz,
            bool(m <= 1 or m >= sig.size - 2))


def pins():
    return {os.path.basename(p): open(p).read().strip()
            for p in sorted(glob.glob("/sys/class/ptp/ptp0/pins/SDP*"))}


def calibrate(r, bands, offset, rate, fallback_ifgr):
    """Per-band (IFGR, RFGR) landing ADC peak nearest ADC_TARGET and at most ADC_CEIL."""
    out = {}
    print(f"\nper-band gain calibration (target ADC ~{ADC_TARGET}, ceiling {ADC_CEIL}):")
    for nm, f in bands:
        trials = []
        for rf in (0, 1, 2):
            for g in (20, 26, 32, 38, 44, 50, 56, 59):
                try:
                    r.set_ifgr(g)
                    r.set_rfgr(rf)
                    r.set_freq(f - offset)
                    x, _ = r.capture(int(rate * 0.25))
                except Exception:
                    continue
                if x is None:
                    continue
                trials.append((float(np.abs(x).max()), g, rf))
            if trials and min(t[0] for t in trials) <= ADC_CEIL:
                break
        under = [t for t in trials if t[0] <= ADC_CEIL]
        if under:
            pk, gi, gr = min(under, key=lambda t: abs(t[0] - ADC_TARGET))
        elif trials:
            pk, gi, gr = min(trials, key=lambda t: t[0])
        else:
            pk, gi, gr = float("nan"), fallback_ifgr, 0
        out[nm] = (gi, gr)
        # Persist the trials, not just the choice. On 2026-09-24 the run read 0.67-0.74
        # where calibration had measured <= 0.40 at the same nominal gain, and the cause
        # could not be diagnosed because these peaks lived only in terminal scrollback.
        # A calibration IS a measurement and the retain-the-raw rule applies to it.
        CAL_TRIALS[nm] = {"chosen": [gi, gr], "chosen_peak": pk, "cap_secs": 0.25,
                          "trials": [[t[0], t[1], t[2]] for t in trials]}
        flag = "" if not (pk > ADC_CEIL) else "   *** cannot reach ceiling -- hot band ***"
        print(f"  {nm:12s} IFGR {gi:3d} RFGR {gr}  ADC {pk:.2f}{flag}", flush=True)
    return out



def install_unwind_handlers():
    """Make SIGTERM/SIGHUP unwind the stack so `finally` blocks actually run.

    ⚠ THIS EXISTS BECAUSE A `finally` IS NOT ENOUGH, AND I LEARNED THAT THE EXPENSIVE WAY.
    Python's default SIGTERM disposition terminates the process WITHOUT unwinding, so a restore
    written in a `finally` specifically to survive a kill does not survive `kill`. On
    2026-09-24 the HF survey was stopped with SIGTERM, its SDP1 restore never ran, and the
    next tool then read the comb as "already off" and skipped its own restore in turn -- the
    comb would have been left disarmed overnight with nothing erroring anywhere.

    Raising from the handler converts the signal into an ordinary exception, which unwinds
    normally. SIGINT already behaves this way; SIGTERM and SIGHUP do not until told to.

    Note the one limit: if the process is inside a long C call (a SoapySDR capture, say) the
    handler runs when Python next regains control, so the unwind is prompt but not instant.
    """
    import signal

    def _unwind(signum, _frame):
        raise KeyboardInterrupt(f"signal {signal.Signals(signum).name}")

    for s in (signal.SIGTERM, signal.SIGHUP):
        try:
            signal.signal(s, _unwind)
        except (ValueError, OSError):
            pass        # not the main thread, or the platform will not allow it

def main():
    install_unwind_handlers()
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=2e6)
    ap.add_argument("--offset", type=float, default=25e3, help="tune BELOW the station")
    # DEFAULT 3, NOT 4, AND THE REASON IS ARITHMETIC: the gain A/B alternates every cycle,
    # so a blank cadence sharing a factor of 2 with it puts every blank on the SAME arm --
    # gcd(4,2)=2 gave 30 base-arm blanks and ZERO quiet-arm ones, leaving the quiet arm with
    # no background of its own. gcd(3,2)=1 alternates. Interleaving two conditions is not
    # enough; their PERIODS must be coprime or one silently nests inside the other.
    ap.add_argument("--blank-every", type=int, default=3, metavar="N",
                    help="every N cycles, also measure a BLANK offset beside each band, "
                         "rotating through BLANK_OFFSETS_HZ. This is the control the "
                         "2026-09-24 run lacked: all eight tunes were real stations, so "
                         "nothing measured what carrier() returns where no carrier exists. "
                         "Costs ~1/N of the run's visits. 0 disables.")
    ap.add_argument("--ab-gain-step", type=int, default=12, metavar="DB",
                    help="interleave a quieter arm this many IFGR steps down on odd "
                         "cycles, so headroom is tested WITHIN each band instead of "
                         "being confounded with it. 0 disables.")
    ap.add_argument("--ifgr", type=float, default=52.0, help="fallback; REDUCTION, lower = more")
    ap.add_argument("--rfgr", type=float, default=0.0)
    ap.add_argument("--secs", type=float, default=2.0)
    ap.add_argument("--hours", type=float, default=2.0)
    ap.add_argument("--include-noaa", action="store_true")
    ap.add_argument("--comb-off", action="store_true")
    ap.add_argument("--ptp-dev", dest="dev", default="/dev/ptp0")
    ap.add_argument("--out", default="/home/bob/hfsurvey.jsonl")
    A = ap.parse_args()

    import rspcap
    import require_signals as RS
    from radiolock import radio
    sd_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdpout.py")

    bands = STATIONS + (NOAA if A.include_noaa else [])
    print(f"comb clearance per band (window is +-{WINDOW_HZ:.0f} Hz):")
    for nm, f in bands:
        c = comb_clearance(f)
        verdict = ("*** IN THE WINDOW -- VOID with the comb on ***" if c < WINDOW_HZ
                   else "thin margin" if c < 1200 else "clear")
        print(f"  {nm:12s} {f/1e6:8.3f} MHz  nearest comb feature {c:8.0f} Hz  {verdict}")

    # TWO locks: the comb is bench-wide, and a receiver lock protects nobody else's capture.
    with radio("bbgresearch-survey-11", "HF time-station survey: SDP1 OFF", device="comb"), \
         radio("bbgresearch-survey-11", "HF time-station survey", device="rspduo"):
        p0 = pins()
        comb_was = p0.get("SDP1", "0 0").split()[0] == "2"
        print(f"\npins as found: {p0}   (comb {'ARMED' if comb_was else 'off'})")
        try:
            if A.comb_off and comb_was:
                RS.off(A.dev, 1, 1, sdpout=sd_)
                time.sleep(1.5)
                assert pins().get("SDP1", "0 0").split()[0] != "2", \
                    "SDP1 did not go off -- refusing to run, two bands would be void"
                print(f"  SDP1 DISARMED (Bob-authorised); will restore to {p0['SDP1']!r}")

            r = rspcap.Rsp(rate=A.rate, freq=bands[0][1] - A.offset,
                           ifgr=A.ifgr, rfgr=A.rfgr)
            gains = calibrate(r, bands, A.offset, A.rate, A.ifgr)

            t_end = time.time() + A.hours * 3600.0
            cyc = 0
            with open(A.out, "w") as fh:
                fh.write(json.dumps({"kind": "hdr", "t": time.time(), "pins": p0,
                                     "rate": A.rate, "secs": A.secs, "offset": A.offset,
                                     "gains": {k: list(v) for k, v in gains.items()},
                                     "cal_trials": CAL_TRIALS,
                                     "conditions": r.conditions()}) + "\n")
                fh.flush()
                _warned_hot = set()
                arm = None
                while time.time() < t_end:
                    for nm, f in bands:
                        if time.time() >= t_end:
                            break
                        # One blank per band every --blank-every cycles, rotating through the
                        # four offsets so each band accumulates all four over the run.
                        visits = [(nm, f, None)]
                        if A.blank_every and cyc % A.blank_every == 0:
                            bo = BLANK_OFFSETS_HZ[(cyc // A.blank_every) % len(BLANK_OFFSETS_HZ)]
                            visits.append((nm, f + bo, bo))
                        for nm_, f_, blank_off in visits:
                            if time.time() >= t_end:
                                break
                            t0 = time.time()
                            gi, gr = gains.get(nm_, (A.ifgr, A.rfgr))
                            # HEADROOM A/B, INTERLEAVED WITHIN THE BAND (Caleb, 2026-09-24:
                            # "a control where the signal supplied both arms itself, so no
                            # configuration could differ between them -- worth more than
                            # repeats"). The 2026-09-24 run gave every band ONE gain, so
                            # headroom was PERFECTLY CONFOUNDED WITH BAND: all five compressed
                            # bands sat at IFGR 20/32 and all three clean ones at 50, and
                            # "this band is compressed" could not be separated from "this band
                            # is different". Alternating the gain by cycle puts both arms under
                            # the same propagation, the same minute and the same antenna, so
                            # the difference is the gain and nothing else.
                            if A.ab_gain_step:
                                gi = min(59, gi + A.ab_gain_step) if (cyc % 2) else gi
                                arm = "quiet" if (cyc % 2) else "base"
                            try:
                                r.set_ifgr(gi)
                                r.set_rfgr(gr)
                                lo = r.set_freq(f_ - A.offset)
                                x, _ = r.capture(int(A.rate * A.secs))
                                snr, off, edge = carrier(x, A.rate, f_ - lo)
                                rec = dict(kind="blk", cyc=cyc, t=t0, name=nm_, f=f_, lo=lo,
                                           ifgr=gi, rfgr=gr, snr_db=snr, off_hz=off, edge=edge,
                                           arm=(arm if A.ab_gain_step else None),
                                           blank_off_hz=blank_off,
                                           adc_peak=float(np.abs(x).max()),
                                           comb_clear_hz=comb_clearance(f_))
                            except Exception as e:
                                rec = dict(kind="blk", cyc=cyc, t=t0, name=nm_, f=f_,
                                           err=repr(e)[:160])
                            # THE CHECK THAT WAS MISSING, 2026-09-24. ADC_CEIL was a named
                            # constant, adc_peak was computed on every block, and the two were
                            # never compared -- so 985 of 1576 blocks in a 68-minute run
                            # exceeded the ceiling the calibration had just enforced, and five
                            # bands' verdicts had to be downgraded afterwards. A gate is DATA:
                            # record it in the row AND say it out loud once per band, so it is
                            # visible in the first minute rather than in a later audit.
                            pk = rec.get("adc_peak")
                            if pk is not None and pk > ADC_CEIL and blank_off is None:
                                rec["over_ceil"] = True
                                if nm_ not in _warned_hot:
                                    _warned_hot.add(nm_)
                                    print(f"  *** {nm_}: ADC peak {pk:.3f} EXCEEDS ceiling "
                                          f"{ADC_CEIL} at IFGR {gi} -- band is COMPRESSED and "
                                          f"its rows are not comparable with clean ones. "
                                          f"Calibration chose this gain at <= {ADC_CEIL}, so "
                                          f"something changed between calibration and run.",
                                          flush=True)
                            fh.write(json.dumps(rec) + "\n")
                            fh.flush()
                            if cyc % 5 == 0:
                                print(f"  cyc {cyc:4d} {nm_:12s} "
                                      f"SNR {rec.get('snr_db', float('nan')):6.2f} dB  "
                                      f"off {rec.get('off_hz', float('nan')):+8.2f} Hz  "
                                      f"adc {rec.get('adc_peak', float('nan')):.2f}", flush=True)
                    cyc += 1
            print(f"done: {cyc} cycles -> {A.out}")
        finally:
            # ⚠ IN A `finally` ON PURPOSE. Without it, a kill or a crash leaves SDP1 disarmed
            # with nobody told, and the comb is bench-wide -- the next capture silently loses
            # its reference. `correct-end-state-dangerous-interval` is exactly this shape.
            if A.comb_off and comb_was:
                RS.arm(A.dev, 1, 1, COMB, sdpout=sd_)
                time.sleep(1.0)
                p1 = pins()
                print(f"RESTORED pins: {p1}  " + ("matches as-found" if p1 == p0
                      else "*** MISMATCH -- CHECK SDP1 BY HAND ***"), flush=True)


if __name__ == "__main__":
    main()
