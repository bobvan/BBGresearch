#!/usr/bin/env python3
"""wwvrsp -- run the WWV tick chain on the RSPduo instead of a dongle.

WHY THE RSPduo SHOULD WIN AT HF, and what to check rather than assume:

  14 bits against 8          -- the dongle's modulation was 13.8 dB C/N in +-1200 Hz and
                                the ticks were below it; 6 more bits is 36 dB of range
  REAL front-end filtering   -- direct sampling has none, so everything below 28.8 MHz
                                folds in. WWV 15 and 20 aliased to 13.80 and 8.80 MHz.
  clock -0.035 ppm           -- against the dongle's +1.0086 ppm, so the carrier should
                                appear within -0.35 Hz of nominal at 10 MHz. That is a
                                30x tighter identity check than the dongle allowed.

THREE TRAPS THIS HARDWARE HAS AND THE DONGLE DOES NOT:

  1. GAIN IS A REDUCTION, NOT A GAIN. `ifgr`/`rfgr` are attenuations -- a LARGER number
     means LESS signal. `rspcap.gain_direction()` exists because that was measured rather
     than assumed. Weak HF wants LOW ifgr, bounded by ADC peak < 0.4 (compression).
  2. ONE INTERNAL COMPRESSION LIMIT across bands, so a strong out-of-band signal costs
     you in-band headroom even though it is filtered later.
  3. NO HARDWARE TIMESTAMPS. Fine here -- the tick fold is relative -- but it means this
     receiver cannot do comb-referenced absolute timing the way the dongle chain does.

AND THE ONE TRAP IT SHARES, which cost a morning: TUNE OFF THE STATION. The DC offset
lands at the tune frequency whatever the receiver, and a 72 dB spike on top of the carrier
is what the dongle chain was demodulating before this was caught.
"""
import argparse, sys, os, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from wwvtick import coherent_demod, tone_power, second_profile, minute_code_score, \
                    discover_pattern, MINUTE_CODE_MIN_DB


def audio_lines(a, rate, bw):
    E = np.abs(np.fft.rfft(a * np.hanning(a.size))) ** 2
    f = np.fft.rfftfreq(a.size, 1.0 / rate)
    med = np.median(E[(f > 20) & (f < 0.85 * bw)])
    def g(hz, w):
        m = (f > hz - w) & (f < hz + w) & (f < 0.9 * bw)
        return 10 * np.log10(E[m].max() / med) if m.any() else float("nan")
    return {h: g(h, w) for h, w in ((100, 3), (440, 4), (500, 4), (600, 4),
                                    (1000, 6), (1200, 6), (1500, 6))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--station", type=float, default=10e6)
    ap.add_argument("--offset", type=float, default=25e3, help="tune BELOW the station")
    ap.add_argument("--rate", type=float, default=2e6)
    ap.add_argument("--bandwidth", type=float, default=200e3)
    ap.add_argument("--secs", type=float, default=180.0)
    ap.add_argument("--ifgr", type=float, default=40.0, help="REDUCTION: lower = more gain")
    ap.add_argument("--rfgr", type=float, default=0.0)
    ap.add_argument("--demod-bw", type=float, default=1200.0)
    ap.add_argument("--tone", type=float, default=1000.0)
    a = ap.parse_args()

    import rspcap
    from radiolock import radio

    with radio("wwvrsp", what=f"WWV tick chain at {a.station/1e6:.3f} MHz",
               resource="rspduo"):
        r = rspcap.Rsp(rate=a.rate, freq=a.station - a.offset,
                       bandwidth=a.bandwidth, ifgr=a.ifgr, rfgr=a.rfgr, agc=False)
        print(f"  RSPduo: rate {r.rate/1e6:.3f} MS/s  tuned {r.freq/1e6:.6f} MHz  "
              f"bw {r.bandwidth/1e3:.0f} kHz  ifgr {r.ifgr} rfgr {r.rfgr}  agc {r.agc}",
              flush=True)
        print(f"  station {a.station/1e6:.3f} MHz sits +{a.offset/1e3:.0f} kHz from DC",
              flush=True)
        x, rep = r.capture(int(r.rate * a.secs))

    if x is None or not rep.get("clean"):
        sys.exit(f"  capture not clean: {rep}")
    pk = float(np.max(np.abs(np.real(x))))
    print(f"  captured {x.size/r.rate:.0f} s clean   ADC peak {pk:.3f} "
          f"{'(compressing -- RAISE ifgr)' if pk > 0.4 else '(headroom ok)'}", flush=True)

    a_aud, foff = coherent_demod(x, r.rate, a.offset, bw_hz=a.demod_bw)
    expect = a.station * -0.035e-6
    print(f"  carrier {foff - a.offset:+.2f} Hz from nominal "
          f"(RSPduo clock -0.035 ppm predicts {expect:+.2f} Hz)", flush=True)

    ln = audio_lines(a_aud, r.rate, a.demod_bw)
    print("  audio: " + "   ".join(f"{h} Hz {v:+.1f}" for h, v in ln.items()), flush=True)

    tp = tone_power(a_aud, r.rate, tone_hz=a.tone)
    k = int(r.rate // 200); m = (tp.size // k) * k
    env = tp[:m].reshape(-1, k).mean(axis=1); env -= env.mean()
    E = np.abs(np.fft.rfft(env * np.hanning(env.size))) ** 2
    f = np.fft.rfftfreq(env.size, k / r.rate)
    med = np.median(E[(f > 0.3) & (f < 40)])
    gate1 = 10 * np.log10(E[(f > 0.95) & (f < 1.05)].max() / med)
    print(f"  IS THE {a.tone:.0f} Hz ENERGY GATED AT 1 Hz?  1 Hz line {gate1:+.1f} dB "
          f"{'-- YES, tick train' if gate1 > 12 else '-- no, not a tick train'}", flush=True)

    amp, phase, _ = second_profile(tp, r.rate, a.secs)
    rot, db = minute_code_score(amp)
    print(f"  tick phase {phase*1000:.1f} ms   minute-code {db:+.2f} dB   gate "
          f"{MINUTE_CODE_MIN_DB:+.1f}  -> "
          f"{'STRUCTURE FOUND' if db >= MINUTE_CODE_MIN_DB else 'not found'}", flush=True)
    try:
        found, zs, nmin = discover_pattern(amp)
        print(f"  discovered gaps over {nmin} min: {found or '()'}", flush=True)
    except ValueError as e:
        print(f"  discovery: {e}", flush=True)


if __name__ == "__main__":
    main()
