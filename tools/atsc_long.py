#!/usr/bin/env python3
"""One dongle on one ATSC channel, all night: stability and availability.

Two things a survey needs and usually omits, logged per block for hours:

  STABILITY   the pilot's frequency, for ADEV and TDEV -- now COMB-REFERENCED.

              The previous version of this file said "the comb is NOT visible on this
              receiver at UHF at any gain".  That is RETRACTED: it rested on an odd-vs-even
              discriminant which is invalid at high harmonic number (even/odd = |tan(pi*n*e)|,
              unbounded, and n ~ 16000 here).  Re-measured on-grid vs mid-grid, the comb is
              +15.73 dB at 521 MHz at the SAME 30 dB pad, rising to +19.74 at 40.2 dB gain.

              So the dongle's own TCXO CAN be removed, and this file now removes it.  Every
              block fits the comb grid and reports both the raw pilot and a corrected one.
              Without that, every stability figure is an upper bound on the TRANSMITTER with
              the receiver's oscillator folded in -- which is the limitation the 2026-09-16
              run recorded and could not lift.

              ONLY THE GRID SPACING IS USED -- never its phase.  The comb's PM sidebands sit
              at k*f_m and displace every line by the SAME amount, so they enter the fitted
              INTERCEPT and cancel out of the SLOPE.  A frequency de-embedding off the slope
              is therefore immune to them; an epoch or phase claim off the intercept is not,
              and must not be made from this data.
  AVAILABILITY  PN511 field syncs recovered per block.  "Usable a quarter of the time in
              third-of-a-second stretches" is a far more actionable statement than a level,
              and it is the axis occupancy surveys leave out.

Every block records saturation and the librtlsdr loss verdict so bad blocks can be excluded
afterwards rather than quietly averaged in.  The log is flushed per block and a stop file ends
the run, so killing this is always safe.

Usage: atsc_long.py <chan> <hours> [--secs S] [--period P] [--gain G] [--serial S]
"""
import sys, os, time, argparse, numpy as np
# ORDER MATTERS AND THE OLD ORDER WAS WRONG.  /home/bob was inserted LAST, so it won --
# and it holds a stale rtldirect.py that calls rtlsdr_cancel_async() from inside the
# libusb callback.  Above ~2^19 samples that cancel does not take: one 2^20 request
# delivered 118,226,944 samples and wedged the dongle.  These blocks are 4.8e6 samples,
# ~9x that threshold, and this run is unattended.  The script's own directory wins now.
sys.path.insert(0, "/home/bob")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inspect
import pn511_core as P
from radiolock import radio as _radio
from rtldirect import Rtl, serial_of, _lib
from pair_long import pilot_freq, RATE

# LOAD combcompress BY EXPLICIT PATH, not by name.  An imported module can re-order
# sys.path underneath us -- pair_long did exactly that, re-inserting /home/bob at position
# 0, which silently resolved this import to a STALE copy with no fit_grid.  It failed loudly
# here; had the stale copy merely been an older fit_grid it would have failed silently and
# produced a plausible wrong scale.  Bind the file, not the name.
import importlib.util as _ilu
_cc_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "combcompress.py")
if not os.path.exists(_cc_path):
    raise SystemExit(f"REFUSING: {_cc_path} not deployed -- comb referencing is the point of this run")
_spec = _ilu.spec_from_file_location("_combcompress_local", _cc_path)
_cc = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_cc)
fit_grid, COMB, MIN_LINES, RESID_MAX_FRAC = (_cc.fit_grid, _cc.COMB, _cc.MIN_LINES,
                                             _cc.RESID_MAX_FRAC)
print(f"  combcompress: {_cc_path}", flush=True)

# Assert the FIX, not a version string: the repaired capture() cancels from a separate
# thread and carries a hard deadline, and it is the only one with `timeout_factor`.
if "timeout_factor" not in inspect.signature(Rtl.capture).parameters:
    raise SystemExit(
        f"REFUSING: {inspect.getsourcefile(Rtl)} is the OLD rtldirect -- it cancels from "
        f"the callback and wedges the dongle above ~2^19 samples. This run asks for "
        f"{int(RATE*2.0):,}.")


def comb_scale(x, rate, notch_bb=(), notch_hz=25e3, comb=None):
    """Dongle frequency-scale error from the comb grid: returns (scale, spacing_hz, n, resid).

    `scale` is (1+eps) with f_true = f_apparent * scale.  Sign derivation, because getting it
    backwards DOUBLES the error instead of removing it and looks entirely plausible: a crystal
    error eps puts the LO at LO_req*(1+eps) and the rate at R_req*(1+eps), so a signal at true
    RF f lands at apparent baseband b = f/(1+eps) - LO_req and the 32 kHz comb appears as
    32000/(1+eps).  Hence (1+eps) = COMB/measured_spacing.  Asserted in --selftest.

    FOLD FIRST, THEN FIT -- and this is not the obvious way round.
    combcompress.fit_grid picks the strongest local maxima and fits them.  That is right on a
    quiet band and WRONG here: this capture sits inside a full-power ATSC channel, so the
    payload's random peaks outrank individual comb lines and the picker returns a mixture.
    Measured on real data: it reported spacings of 28.0-29.9 kHz against a true 32.0 kHz, with
    3 kHz residuals, on four consecutive blocks -- while a fold of the SAME captures showed the
    comb at +35.5 dB.  The lines were never missing; they were never individually dominant.

    So: fold modulo the comb spacing (averaging all 75 lines at once, which suppresses payload
    peaks by ~sqrt(75)), take the grid phase from the fold, and only then measure each line
    where it is PREDICTED to be.  nfft is chosen so the spacing is an integer number of bins
    (32 kHz = 32768 bins at 2.4 MS/s, nfft 2457600) so the fold needs no interpolation.

    Only the SPACING is returned.  The grid PHASE is discarded: the comb's PM sidebands sit at
    k*f_m and displace every line by the same amount, entering the fitted intercept and
    cancelling out of the slope.  Frequency de-embedding off the slope is immune to them; an
    epoch claim off the phase is not, and must not be made from this data.
    """
    comb = COMB if comb is None else comb
    per = int(round(rate / comb))                 # 75 spacings across the band
    if abs(rate / comb - per) > 1e-9:
        raise ValueError(f"rate/comb = {rate/comb} is not an integer; the fold needs it to be")
    spb = 1 << int(np.floor(np.log2(x.size / per)))   # bins per spacing, a power of two
    n = per * spb
    if n > x.size:
        return float("nan"), float("nan"), 0, float("nan")
    binhz = rate / n
    X = np.fft.fft(x[:n] * np.hanning(n))
    Pw = (X.real.astype(np.float64)**2 + X.imag.astype(np.float64)**2)

    # Notch the pilot: it is 5441 Hz off-grid (it can never be ON a 32 kHz line -- see the
    # ledger) but that is well inside a line-search window, and it is ~25 dB above the comb.
    for bb in notch_bb:
        k = int(round(bb / binhz)) % n
        w = max(int(notch_hz / binhz), 4)
        idx = (np.arange(k - w, k + w + 1)) % n
        Pw[idx] = np.median(Pw)

    # MEASURE THE ENSEMBLE, NOT THE LINES.  Individual comb lines do not clear their local
    # floor inside an occupied ATSC channel: measured on real captures, a +13 dB prominence
    # test found 2-4 lines of 75 at 519 MHz while a fold of the same data showed the comb at
    # +35 dB.  The signal-to-noise is in the ENSEMBLE -- folding 75 lines buys ~19 dB -- so
    # the estimator has to live there.  Fold GROUPS of blocks, take each group's grid phase,
    # and fit phase against group position: the slope is the spacing error directly.
    full = Pw.reshape(per, spb).mean(axis=0)
    k0 = int(np.argmax(full))
    snr_fold = 10.0 * np.log10(full[k0] / np.median(full) + 1e-30)
    if snr_fold < 8.0:
        return float("nan"), float("nan"), 0, snr_fold

    G = 5                                   # 5 groups x 15 lines: ~12 dB of fold gain each
    gsz = per // G
    ctr, ph = [], []
    for gi in range(G):
        sub = Pw[gi * gsz * spb:(gi + 1) * gsz * spb].reshape(gsz, spb).mean(axis=0)
        m = int(np.argmax(np.roll(sub, spb // 2 - k0)))   # search near the full-band phase
        m = (m + k0 - spb // 2) % spb
        if sub[m] < np.median(sub) * 10.0 ** (6.0 / 10.0):
            continue
        y0, y1, y2 = (np.log(sub[(m - 1) % spb] + 1e-300), np.log(sub[m] + 1e-300),
                      np.log(sub[(m + 1) % spb] + 1e-300))
        den = y0 - 2 * y1 + y2
        d = 0.5 * (y0 - y2) / den if den != 0 else 0.0
        if not np.isfinite(d) or abs(d) > 1.0:
            d = 0.0
        pp = m + d
        if ph and pp - ph[-1] > spb / 2: pp -= spb        # keep the progression continuous
        if ph and pp - ph[-1] < -spb / 2: pp += spb
        ctr.append((gi + 0.5) * gsz); ph.append(pp)
    if len(ctr) < 3:
        return float("nan"), float("nan"), len(ctr), snr_fold

    ctr = np.asarray(ctr, float); ph = np.asarray(ph, float)
    A = np.vstack([ctr, np.ones(ctr.size)]).T
    sl, ic = np.linalg.lstsq(A, ph, rcond=None)[0]
    resid = float(np.std(ph - (sl * ctr + ic)))
    sp = (spb + sl) * binhz                 # bins per line = nominal + measured drift per line
    if not (0.5 * comb < sp < 1.5 * comb):
        return float("nan"), sp, len(ctr), resid
    return comb / sp, sp, len(ctr), resid


def _selftest():
    """Recover a KNOWN dongle scale error from a synthetic comb. The point is the SIGN.

    Built the way the hardware builds it: true eps, comb lines at exact multiples of 32 kHz,
    a pilot at a known true RF, each mapped to apparent baseband by b = f/(1+eps) - LO_req.
    A returned 1/(1+eps) instead of (1+eps) doubles the error rather than removing it, and
    every number still looks plausible -- so the test asserts the direction, not just the size.
    Payload noise is included at a level that defeats a strongest-peaks picker, which is the
    condition that broke the first implementation on real data.
    """
    rate, lo = RATE, 519.209e6
    nsamp = 2457600
    pilot_true = 518.309440559e6
    rng = np.random.default_rng(3)
    for eps in (+12e-6, -30e-6, 0.0):
        t = np.arange(nsamp) / rate
        x = (0.05 * (rng.standard_normal(nsamp) + 1j * rng.standard_normal(nsamp))).astype(np.complex64)
        for k in range(int(np.ceil((lo - 1.15e6) / COMB)), int((lo + 1.15e6) / COMB) + 1):
            b = (k * COMB) / (1.0 + eps) - lo
            x += (0.02 * np.exp(2j * np.pi * b * t)).astype(np.complex64)
        x += (0.5 * np.exp(2j * np.pi * (pilot_true / (1.0 + eps) - lo) * t)).astype(np.complex64)
        sc, sp, nl, rs = comb_scale(x, rate, notch_bb=(pilot_true / (1.0 + eps) - lo,))
        fbb, _ = pilot_freq(x, rate, pilot_true - lo)
        raw, corr = lo + fbb, (lo + fbb) * sc
        er, ec = ((raw - pilot_true) / pilot_true * 1e6, (corr - pilot_true) / pilot_true * 1e6)
        print(f"  eps {eps*1e6:+7.2f} ppm | fit {(sc-1)*1e6:+7.2f} ppm, {nl} groups, "
              f"resid {rs:.2f} Hz | raw {er:+7.3f} ppm -> corrected {ec:+8.4f} ppm")
        assert nl >= 3, f"only {nl} groups"   # nl is now GROUPS, not lines
        assert abs((sc - 1.0) - eps) < 0.5e-6, f"scale wrong: {(sc-1)*1e6:+.3f} vs {eps*1e6:+.3f}"
        assert abs(ec) < 0.05, f"error not removed: {ec:+.4f} ppm"
        if eps != 0.0:
            assert abs(ec) < abs(er) / 10, f"SIGN INVERTED: {er:+.3f} -> {ec:+.3f} ppm"
    print("selftest OK -- scale recovered, sign correct, error removed not doubled")


def index_of(serial):
    """Address the dongle by SERIAL, never by USB index -- index order is not stable across
    a replug and taking the wrong radio is a silent failure."""
    for i in range(_lib.rtlsdr_get_device_count()):
        if serial_of(i) == serial: return i
    raise SystemExit(f"dongle {serial!r} not found")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest(); raise SystemExit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("chan", type=int); ap.add_argument("hours", type=float)
    ap.add_argument("--secs", type=float, default=2.0)
    ap.add_argument("--period", type=float, default=10.0)
    ap.add_argument("--gain", type=float, default=30.0)
    ap.add_argument("--serial", default="BBG0")
    ap.add_argument("--out", default="/home/bob/atsc_long.csv")
    ap.add_argument("--iq-every", dest="iq_every", type=int, default=0,
                    help="save 2^21 raw samples every N blocks, for offline comb work")
    ap.add_argument("--iqdir", default="/home/bob/iq")
    ap.add_argument("--stop", default="/home/bob/STOP_ATSC")
    A = ap.parse_args()

    # SNAP THE GAIN TO A REAL TUNER STEP so the recorded condition is the one used.
    # 30.0 dB is NOT an R820T2 step -- it lands on 29.7 -- and rtlsdr_get_tuner_gain
    # returns a CACHED COPY of the request, so the readback echoes rather than measures.
    # The 2026-09-16 run recorded "gain 30.0"; the hardware used 29.7. Same physical gain,
    # so the repeat is still controlled -- only the label was ever wrong.
    _steps = _cc.tuner_steps(0)
    _g = min(_steps, key=lambda t: abs(t - A.gain))
    if abs(_g - A.gain) > 0.05:
        print(f"  gain {A.gain:.1f} dB is not a tuner step -- using {_g:.1f} dB", flush=True)
    A.gain = _g

    if A.iq_every:
        os.makedirs(A.iqdir, exist_ok=True)

    low = P.channel_edge(A.chan); pilot = low + P.PILOT_OFFSET
    tune = pilot + 0.9e6
    idx = index_of(A.serial)
    ref_lo = tune
    deadline = time.time() + A.hours*3600
    print(f"ch{A.chan} pilot {pilot/1e6:.6f} MHz on {A.serial}, {A.secs}s every {A.period}s "
          f"for {A.hours} h -> {A.out}", flush=True)

    with _radio("bbgresearch-survey-11", f"overnight ch{A.chan} on {A.serial}",
                resource=f"rtl={A.serial}"):
        new = not os.path.exists(A.out)
        fh = open(A.out, "a")
        if new:
            fh.write("# t_unix,blk,pilot_hz,f_meas_hz,f_corr_hz,comb_ppm,comb_sp_hz,"
                     "comb_n,comb_resid_hz,amp,sigma_best,sigma_med,n_over,"
                     "n_slots,jitter_ns,field_ppm,sat,clean\n")
        blk = 0; nbad = 0
        ref = None
        while time.time() < deadline and not os.path.exists(A.stop):
            t0 = time.time()
            try:
                RX = Rtl(index=idx, rate=RATE, freq=tune, direct=0, gain=A.gain)
                x, rep = RX.capture(int(RATE*A.secs)); lo = RX.freq; RX.close()
                sat = float(np.mean((np.abs(x.real) > 0.98) | (np.abs(x.imag) > 0.98)))
                fbb, amp = pilot_freq(x, RATE, pilot-lo)
                fm = lo + fbb
                # Comb fit on the SAME capture -- same LO, same sample clock, same block.
                # Fitting a separate capture would leave the TCXO free to move between them.
                # DIAGNOSTIC ONLY TONIGHT.  The fold shows the comb at +31..+36 dB at every
                # frequency tried, but individual lines do not clear their local floor inside
                # an occupied ATSC channel (2-4 of 75 passed a +13 dB prominence test), and the
                # ensemble estimator is not yet validated against real in-channel data -- only
                # against synthetic.  Running an unvalidated estimator unattended for hours
                # would produce a plausible number with nothing to check it against, which is
                # this project's most repeated failure.  So: record what the comb does, save
                # raw IQ periodically, and finish the estimator offline where it can be judged.
                sc, sp, nl, rs = comb_scale(x, RATE, notch_bb=(pilot - lo,))
                fcorr = fm * sc if np.isfinite(sc) else float("nan")
                cppm = (sc - 1.0) * 1e6 if np.isfinite(sc) else float("nan")
                if A.iq_every and blk % A.iq_every == 0:
                    np.save(f"{A.iqdir}/ch{A.chan}_{int(t0)}.npy", x[:1 << 21])
                if ref is None or abs(lo-ref_lo) > 1.0:
                    ref_lo = lo
                    ref = P.reference(RATE, lo, fm, [(-0.3e6, 2.1e6)])
                s = P.score(P.correlate(x, ref), RATE)
                del x
                fppm = ((s.get("field_period_s", float("nan"))-P.FIELD_T)/P.FIELD_T*1e6
                        if s.get("field_period_s") else float("nan"))
                fh.write(f"{t0:.3f},{blk},{pilot:.4f},{fm:.4f},{fcorr:.4f},"
                         f"{cppm:.6f},{sp:.6f},{nl},{rs:.4f},{amp:.1f},"
                         f"{s['best']:.2f},{s['median']:.2f},{s['n_over']},{s['n_slots']},"
                         f"{s.get('jitter_ns',float('nan')):.2f},{fppm:.4f},"
                         f"{sat:.5f},{1 if rep.get('clean') else 0}\n")
            except Exception as ex:
                nbad += 1
                fh.write(f"{t0:.3f},{blk},{pilot:.4f},nan,nan,nan,nan,0,nan,"
                         f"nan,nan,nan,0,0,nan,nan,nan,0\n")
                print(f"  blk {blk} FAILED: {ex}", flush=True)
            fh.flush()
            if blk % 60 == 0:
                print(f"  blk {blk} {time.strftime('%H:%M:%S')} "
                      f"({nbad} failed so far)", flush=True)
            blk += 1
            dt = A.period - (time.time()-t0)
            if dt > 0: time.sleep(dt)
        fh.close()
        print(f"finished: {blk} blocks, {nbad} failed", flush=True)
