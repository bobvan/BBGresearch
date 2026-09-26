#!/usr/bin/env python3
"""VOR stability, per block, on a REAL VOR -- the row the ledger never had.

The struck rank-3 row rested on 112.0001 MHz, which the 2026-09-24 toggle showed to be our own
comb. So there is no valid VOR stability measurement in the record at all, and its headline
claim -- "ADEV still falling at tau=30 s, therefore SNR-limited not stability-limited" -- was a
statement about our injector. This rebuilds it on carriers proved real by that same toggle:

    110.00 MHz  70.06 dB, comb-independent   <- the strongest carrier anywhere in the ledger
    108.40 MHz  37.30 dB, DPA Du Page, off-air, and exactly MID-GRID

THREE OBSERVABLES PER BLOCK, because VOR carries more than a carrier.
  * the CARRIER, the fine observable (~9 ns per cycle at 110 MHz);
  * the 9960 Hz FM SUBCARRIER, upper and lower, which is derived from the station's own
    reference -- so carrier/subcarrier COHERENCE separates transmitter-reference wander from
    receiver and path effects, for free, in the same capture. The same check on ATSC tracked
    pilot against symbol clock to 0.016-0.019 ppm.
  * the COMB, whose line spacing gives the receiver's clock scale so the dongle's TCXO can be
    divided out rather than blamed.

⚠ WINDOWS ARE DELIBERATELY TIGHT. The comb spoils +-16 kHz around every line via its PM
sidebands at +-k*4457 Hz; at 110.00 (mid-grid, lines at +-16000) the k=3 sideband sits 2629 Hz
out, and the 9960 Hz subcarrier is 1583 Hz from the k=1. A wide search would find those instead.
Carrier and subcarrier are therefore searched +-300 Hz about their MEASURED positions, not
+-several kHz about nominal.

⚠ TUNER MODE at VHF, and gain set from the LOUDEST channel visited, not the first -- the
2026-09-24 run set gain off a quiet channel and every capture came back at ADC 0.49-0.72
against a 0.2-0.4 target. adc_peak is logged per block.
"""
import sys, os, json, time, argparse
import numpy as np
sys.path.insert(0, "/home/bob"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SUBCARRIER_HZ = 9960.0
COMB = 32000.0


def peak_near(P, binhz, n, k_center, halfwidth_hz):
    hw = max(int(halfwidth_hz / binhz), 2)
    idx = (np.arange(k_center - hw, k_center + hw + 1)) % n
    w = P[idx]
    m = int(np.argmax(w))
    # parabolic interpolation on the log magnitude -- sub-bin, and it matters at these tau
    if 0 < m < w.size - 1 and w[m] > 0:
        a, b, c = np.log(w[m-1] + 1e-30), np.log(w[m] + 1e-30), np.log(w[m+1] + 1e-30)
        d = 0.5 * (a - c) / (a - 2*b + c) if (a - 2*b + c) != 0 else 0.0
    else:
        d = 0.0
    off_bins = (m - hw) + float(np.clip(d, -1, 1))
    floor = float(np.median(P[(np.arange(k_center - 20*hw, k_center + 20*hw + 1)) % n]))
    return off_bins * binhz, 10.0 * np.log10(float(w[m]) / max(floor, 1e-30))


def comb_ratio(x, rate):
    """Receiver clock scale from the comb's LINE SPACING, so the dongle's TCXO is divided out
    rather than blamed on the transmitter. Returns (scale, n_lines, resid_hz) or None.

    Without this the ADEV below is the DONGLE's -- its within-hour scatter runs 1.8-14.5 ppb,
    which is orders above anything a disciplined transmitter would show, so an uncorrected run
    measures the receiver and calls it the station. The docstring promised this and the first
    version of the file did not do it; caught two minutes into the run."""
    try:
        from comb_scale import comb_scale
        sc, sp, nl, rs = comb_scale(x, rate)
        return (float(sc), int(nl), float(rs))
    except Exception:
        return None


def top2(P, binhz, n, k_center, halfwidth_hz, min_sep_hz=150.0):
    """The two strongest peaks in the window, by amplitude, with their offsets and dB.

    ⚠ THIS REPLACES A HINT-TRACKED SINGLE PEAK, WHICH FAILED IN THE FIRST RUN. That version
    re-centred a +-300 Hz window on the previous block's answer. 110.000 MHz carries TWO
    carriers 511 Hz apart (-535.7 Hz at 68.1 dB and -24.7 Hz at 51.0 dB); the window walked onto
    the weaker one through a handful of intermediate blocks, and thereafter the window EXCLUDED
    the stronger one, so it could not recover. 667 of 1242 blocks measured the wrong signal and
    nothing in the output said so -- the SNR column fell 17 dB and the offset moved 511 Hz, both
    of which look like a fading transmitter rather than a tracking failure.

    A fixed window anchored on NOMINAL cannot walk, and reporting both peaks means a hop is
    visible as the two swapping rank rather than as one series stepping."""
    hw = max(int(halfwidth_hz / binhz), 3)
    idx = (np.arange(k_center - hw, k_center + hw + 1)) % n
    w = P[idx].copy()
    floor = float(np.median(P[(np.arange(k_center - 20*hw, k_center + 20*hw + 1)) % n]))
    out = []
    for _ in range(2):
        m = int(np.argmax(w))
        if w[m] <= 0:
            break
        if 0 < m < w.size - 1:
            a, b, c = (np.log(w[m-1] + 1e-30), np.log(w[m] + 1e-30), np.log(w[m+1] + 1e-30))
            d = 0.5 * (a - c) / (a - 2*b + c) if (a - 2*b + c) != 0 else 0.0
        else:
            d = 0.0
        out.append(((m - hw + float(np.clip(d, -1, 1))) * binhz,
                    10.0 * np.log10(float(w[m]) / max(floor, 1e-30))))
        lo_i, hi_i = max(0, m - int(min_sep_hz/binhz)), min(w.size, m + int(min_sep_hz/binhz))
        w[lo_i:hi_i] = 0.0
    while len(out) < 2:
        out.append((float("nan"), float("nan")))
    return out


def measure(x, rate, f_rf, lo, hint_hz=0.0):
    n = 1 << int(np.floor(np.log2(x.size)))
    X = np.fft.fft(np.asarray(x[:n], dtype=np.complex128) * np.hanning(n))
    P = X.real**2 + X.imag**2
    binhz = rate / n
    # FIXED window on NOMINAL -- never re-centred on the previous answer.
    kc = int(round((f_rf - lo) / binhz))
    pk = top2(P, binhz, n, kc, 1200.0)
    car, snr = pk[0]
    out = {"carrier_off_hz": car, "carrier_snr_db": snr,
           "peak2_off_hz": pk[1][0], "peak2_snr_db": pk[1][1]}
    for name, sgn in (("sub_up", +1), ("sub_lo", -1)):
        ks = int(round((f_rf - lo + car + sgn * SUBCARRIER_HZ) / binhz))
        d, s = peak_near(P, binhz, n, ks, 300.0)
        out[name + "_off_hz"] = sgn * SUBCARRIER_HZ + d
        out[name + "_snr_db"] = s
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default="BBG0")
    ap.add_argument("--freq", type=float, default=110.0e6)
    ap.add_argument("--gain", type=float, default=20.0)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--secs", type=float, default=1.0)
    ap.add_argument("--period", type=float, default=5.0)
    ap.add_argument("--hours", type=float, default=3.0)
    ap.add_argument("--out", default="/home/bob/vorlong.jsonl")
    A = ap.parse_args()
    # A SIGTERM here skips `RX.close()`, and a dongle cancelled from the wrong thread
    # WEDGES until replug -- see `rtldirect-capture-runaway`. This tool does not restore
    # a pin, so the comb is safe either way, but the radio is not.
    try:
        import require_signals as _RS
        _RS.install_unwind_handlers()
    except Exception:
        pass

    from radiolock import radio as _radio
    from rtldirect import Rtl, serial_of, _lib
    from vor_comb_check import find_dongle, pins
    idx = find_dongle(A.serial)
    tune = A.freq + 0.7e6                       # never +0.3: the fixed +300.664 kHz spur

    with _radio("bbgresearch-survey-11", f"VOR stability {A.freq/1e6:.3f} MHz",
                resource=f"rtl={A.serial}"):
        t_end = time.time() + A.hours * 3600.0
        blk, hint, nclean = 0, 0.0, 0
        with open(A.out, "w") as fh:
            fh.write(json.dumps({"kind": "hdr", "freq": A.freq, "tune": tune, "gain": A.gain,
                                 "rate": A.rate, "secs": A.secs, "period": A.period,
                                 "pins": pins(), "t": time.time()}) + "\n"); fh.flush()
            while time.time() < t_end:
                t0 = time.time()
                try:
                    RX = Rtl(index=idx, rate=A.rate, freq=tune, direct=0, gain=A.gain)
                    try:
                        x, _ = RX.capture(int(A.rate * A.secs)); lo = float(RX.freq)
                    finally:
                        RX.close()
                    r = measure(x, A.rate, A.freq, lo, hint)
                    # HALF-BLOCK SPLIT gives a tau0 of secs/2 without a faster cadence, so the
                    # run reaches tau = 1 s -- where the ledger quotes ATSC and FM -- while the
                    # block period stays long enough for a per-block open/close, which is the
                    # capture path that has actually proved reliable here.
                    h = x.size // 2
                    for j, seg in enumerate((x[:h], x[h:])):
                        m = measure(seg, A.rate, A.freq, lo)
                        r[f"half{j}_off_hz"] = m["carrier_off_hz"]
                        r[f"half{j}_snr_db"] = m["carrier_snr_db"]
                    cr = comb_ratio(x, A.rate)
                    if cr:
                        from comb_scale import correct
                        r["comb_scale"], r["comb_lines"], r["comb_resid_hz"] = cr
                        # direct=False: tuner mode, so the 22-bit DDC truncation term does not
                        # apply and correct() returns the scale-only form rather than silently
                        # applying a direct-sampling correction at VHF.
                        r["carrier_corrected_hz"] = correct(
                            A.freq + r["carrier_off_hz"], lo, cr[0], direct=False)
                    r.update(kind="blk", blk=blk, t=t0, lo=lo,
                             adc_peak=float(np.abs(x).max()))
                    nclean += 1
                except Exception as e:
                    r = {"kind": "blk", "blk": blk, "t": t0, "err": repr(e)[:160]}
                fh.write(json.dumps(r) + "\n"); fh.flush()
                if blk % 60 == 0:
                    print(f"  blk {blk:5d}  {(t0-(t_end-A.hours*3600))/60:6.1f} min  "
                          f"carrier {r.get('carrier_off_hz', float('nan')):+8.2f} Hz  "
                          f"snr {r.get('carrier_snr_db', float('nan')):5.1f}  "
                          f"sub {r.get('sub_up_snr_db', float('nan')):5.1f}  "
                          f"adc {r.get('adc_peak', float('nan')):.2f}", flush=True)
                blk += 1
                time.sleep(max(0.0, A.period - (time.time() - t0)))
        print(f"done: {nclean}/{blk} clean -> {A.out}")
