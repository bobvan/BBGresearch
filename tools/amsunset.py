#!/usr/bin/env python3
"""amsunset -- track AM carriers through the sunset skywave transition, COMB-FREE.

WHY THIS RUN EXISTS.  On 2026-09-21 the injector's RF output stopped reaching the
dongles, so everything comb-referenced was blocked.  What survives is a measurement
where the receiver's clock CANCELS rather than being calibrated out: a differential
between two transmitters inside ONE dongle's window.  US AM carriers sit on a 10 kHz
raster, so a 2.4 MHz window at MF holds dozens of them.

WHY SUNSET.  `am-skywave-diurnal` has AM phase at 0.59 m by day and 3.02 m after
sunset -- but as TWO SEPARATE RUNS, which is a comparison whose arms differ in more
than the variable under test.  A continuous run across the transition watches the
ONSET, with every other condition held.  This is the one measurement on the list that
gets worse if it waits.

THE OBSERVABLE IS CARRIER COUNT, NOT PHASE (Survey, and they are right).  The AM census
found 38 "carriers" of which TWO were real -- 720 and 890 kHz, both local Chicago
groundwave.  Distant stations were ABSENT by day.  So what changes across sunset is not
mainly the phase of the two we can already see; it is HOW MANY TRANSMITTERS EXIST.  That
observable needs no absolute frequency, no comb, and no estimator floor -- only the
temporal-stability discriminator, which separated real from artefact by 884x with NO
overlap (real 0.022-0.044 Hz, artefact 38.6-636.8 Hz).

IT CAN MOVE A LEDGER VERDICT.  AM fails the 10 ns arm spec by ~6x, and sqrt(N) cannot
rescue it because reaching 10 ns needs N ~ 40 stations against a census that found 2.  If
skywave takes the count from 2 to 20, AM becomes a NIGHT-ONLY arm rather than never an
arm, and that counting argument has to be rewritten.

A PER-BLOCK SNR GATE IS NOT A GATE.  The first smoke test of this file "found" 118
carriers out of 118 raster slots at min_snr=10 -- every slot passed, which is the tell.
Real carriers are separated from peak-search artefacts AFTER the run, by stability across
blocks, never by a threshold inside one block.

THE CLOCK CANCELS TWO WAYS, and the second is exact:
    measured f_i = f_true_i * (1 + eps)     for the dongle's clock error eps
    DIFFERENCE  f_i - f_j  carries eps only on the ~10 kHz spacing -> ~0.01 Hz at 1 ppm
    RATIO       f_i / f_j  removes eps EXACTLY
so the ratio is the reported observable and the difference is the sanity check.

THREE TRAPS ON THIS BAND, all of which have bitten this project before (credit Caleb):

  1. TUNE OFF THE RASTER.  Carriers are exact multiples of 10 kHz.  Tune to a multiple
     and the dongle's DC spike lands exactly ON a station slot and reads as the
     strongest carrier in the window.  Default fc is offset half a raster.
  2. NOT PHASE-SLOPE.  `am-differential-snr-limited` is RETRACTED -- the "SNR limit"
     was a broken phase-slope estimator.  We use `combrun.peak_at`, which was validated
     against synthetic tones stepped across a bin: it spans 2.25 mHz where Jacobsen raw
     spans 3864 mHz.  **Jacobsen is NOT the right answer here either** -- it is ~1700x
     worse than the estimator we already have.
  3. CARRIER, NEVER CHANNEL POWER, NEVER ONE BLOCK.  Programme material gives ~10 dB of
     scatter and AM's modulation depth makes it worse than FM's.

  plus: a clipped ADC makes every number downstream meaningless while looking healthy.
  MF carries the strongest signals we ever see, so the ADC peak is logged per block.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combrun
import require_signals
from radiolock import radio
import rtldirect

RASTER = 10_000.0


def stations_in_window(fc, rate, lo=530e3, hi=1700e3, guard=0.42):
    """Every 10 kHz raster slot inside the usable part of the window."""
    f0 = fc - guard * rate
    f1 = fc + guard * rate
    k0 = int(np.ceil(max(lo, f0) / RASTER))
    k1 = int(np.floor(min(hi, f1) / RASTER))
    return [k * RASTER for k in range(k0, k1 + 1)]


def measure_block(x, fc, rate, slots):
    """Record EVERY slot's offset from nominal, with no SNR gate.

    The offset (not the absolute Hz) is what `carrier_stability.stability_filter` needs,
    and recording the failures matters as much as the passes -- an artefact's offset
    wanders by tens to hundreds of Hz, and that wander IS the discriminator.
    """
    P, L, n = _spec(x)
    out = {}
    for f in slots:
        pk = combrun.peak_at(P, L, n, fc, rate, f, 0.30 * RASTER)
        if pk:
            out[int(f)] = (round(pk["hz"] - f, 4), round(pk["snr_db"], 2))
    return out


def _spec(x):
    n = len(x)
    w = np.asarray(x, dtype=np.complex128) * np.hanning(n)
    X = np.fft.fftshift(np.fft.fft(w, n * combrun.ZP))
    P = np.abs(X)
    return P, np.log(P + 1e-30), n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resource", default="rtl=BBG1")
    ap.add_argument("--index", type=int, default=1)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--fc", type=float, default=1_115_000.0,
                    help="1115 kHz is CHOSEN: it centres 530-1700 kHz in the window "
                         "(-585..+585 baseband) AND 111.5 raster units is half-raster, so "
                         "the DC spike cannot masquerade as a carrier")
    ap.add_argument("--secs", type=float, default=2.0, help="block length")
    ap.add_argument("--period", type=float, default=10.0, help="seconds between blocks")
    ap.add_argument("--minutes", type=float, default=140.0)
    ap.add_argument("--out", default=os.path.expanduser("~/amsunset.jsonl"))
    ap.add_argument("--iq-every", type=int, default=50,
                    help="retain the raw IQ of 1 block in N (0 = none). THE REDUCTION IS "
                         "IRREVERSIBLE: every question a run's own result raises -- a different "
                         "search window, a better occupancy classifier, a second FFT length -- "
                         "needs the samples back. The 2026-09-21 run kept 3.7 MB of offsets and "
                         "ZERO IQ, so its own follow-up costs another bench window on a band that "
                         "only offers the test in daylight. Full IQ was never possible (31 GB for "
                         "810 blocks against 4.2 GB free) but 1-in-50 is 0.62 GB and 1-in-20 is "
                         "1.56 GB. Sample the raw; do not discard it.")
    ap.add_argument("--iq-dir", default=os.path.expanduser("~/amsunset-iq"))
    a = ap.parse_args()

    if abs((a.fc % RASTER) - RASTER / 2) > 500:
        sys.exit(f"REFUSING: fc={a.fc:.0f} is not ~half a raster off a 10 kHz multiple. "
                 f"The DC spike would land on a station slot and read as the strongest "
                 f"carrier in the window.")

    slots = stations_in_window(a.fc, a.rate)
    n = int(a.rate * a.secs)
    deadline = time.time() + a.minutes * 60
    print(f"fc {a.fc/1e6:.4f} MHz (DC lands between slots), {len(slots)} raster slots "
          f"{slots[0]/1e3:.0f}-{slots[-1]/1e3:.0f} kHz", flush=True)
    print(f"block {a.secs}s every {a.period}s for {a.minutes:.0f} min -> {a.out}", flush=True)

    # Disarm the comb generator for the duration.  See the condition-column note below.
    os.system("sudo python3 %s /dev/ptp0 off --pin 1 --chan 1 >/dev/null 2>&1"
              % os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdpout.py"))

    nb = 0
    with radio("amsunset", what="AM carriers through sunset (comb-free)",
               resource=a.resource), open(a.out, "a") as fh:
        d = rtldirect.Rtl(index=a.index, rate=a.rate, freq=a.fc, direct=2)
        try:
            while time.time() < deadline:
                t0 = time.time()
                x, rep = d.capture(n)
                # ADC LEVEL, MEASURED CORRECTLY.  rtldirect already returns
                # (a-127.5)/127.5, so |v| <= 1.0 IS full scale -- an extra /128 here
                # double-normalised and reported 0.01 for a sample sitting ON the rail.
                # Measured at MF on 2026-09-21: peak 1.0000 but at-rail fraction 0.000%
                # and rms 0.0051 (-46 dBFS).  So the band is NOT clipping; it is very
                # low with a +46 dB crest factor, i.e. a handful of impulses (sferics are
                # native to MF, and a new switch-mode PSU went in an hour earlier).
                # Direct sampling bypasses the tuner, so there is no gain to raise.
                re = np.real(x)
                adc_peak = float(np.max(np.abs(re)))
                adc_rms = float(np.sqrt(np.mean(re.astype(np.float64) ** 2)))
                rail_frac = float(np.mean(np.abs(re) >= 127.0 / 127.5))
                got = measure_block(x, a.fc, a.rate, slots)
                # CONDITION COLUMN: the PIN STATE, not a comb statistic.
                #
                # Survey asked for `comb_grid_db` per block, because the injector being
                # disconnected is WHAT MAKES THIS MEASURABLE -- 36 of the census's 38 false
                # carriers WERE the comb -- and a mid-run reseat would silently make the
                # second half a different experiment.  The intent is right; the statistic
                # cannot carry it AT MF.  Measured on this band, sweeping the notch count:
                #
                #     k=0 -> 65.04 dB   k=8 -> 65.10   k=16 -> 63.66
                #     k=32 -> 60.81     k=64 -> 49.27  k=96 -> 0.00
                #
                # It falls monotonically as carriers are removed, which is RULE 1's own trap
                # (a lone carrier scores like a comb).  And it cannot be notched clean: at
                # k=96 the 20 kHz notches have erased 3.84 MHz of a 2.4 MHz band, so the
                # 0.00 is an erased spectrum, not an absent comb.  Logging it would be
                # logging a number already known to be contaminated.
                #
                # So the condition is guaranteed BY CONSTRUCTION instead of monitored:
                # SDP1 is DISARMED for the run, and the pin is read back every block.  A
                # disarmed pin emits nothing even if Bob reseats the RF cable mid-run --
                # stronger than any monitor, and it is a fact rather than a statistic.
                pins = {}
                for pn in ("SDP0", "SDP1"):
                    try:
                        pins[pn] = open(f"/sys/class/ptp/ptp0/pins/{pn}").read().strip()
                    except Exception:
                        pins[pn] = "?"
                rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       "t": t0, "clean": bool(rep.get("clean")), "adc_peak": adc_peak,
                       "fc": a.fc, "rate": a.rate, "secs": a.secs,
                       "pins": pins,
                       "offsets": {str(k): v[0] for k, v in sorted(got.items())},
                       "snr": {str(k): v[1] for k, v in sorted(got.items())}}
                if a.iq_every and nb % a.iq_every == 0:
                    os.makedirs(a.iq_dir, exist_ok=True)
                    f = os.path.join(a.iq_dir, f"blk{nb:05d}-{rec['utc'].replace(':','')}.npy")
                    np.save(f, x.astype(np.complex64))
                    rec["iq"] = os.path.basename(f)
                fh.write(json.dumps(rec) + "\n"); fh.flush()
                nb += 1
                if nb == 1 or nb % 10 == 0:
                    print(f"  {rec['utc']}  block {nb:3d}  slots {len(got):3d}  "
                          f"SDP1={pins.get('SDP1')}  rms {adc_rms:.4f} "
                          f"rail {rail_frac*100:.3f}%  "
                          f"clean={rec['clean']}", flush=True)
                time.sleep(max(0.0, a.period - (time.time() - t0)))
        finally:
            d.close()
    print(f"done: {nb} blocks -> {a.out}", flush=True)


if __name__ == "__main__":
    main()
