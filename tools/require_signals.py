#!/usr/bin/env python3
"""Preconditions for any run that DEPENDS on the comb or the PPS: arm them, then PROVE them.

THE RULE (Bob, 2026-09-20).  Code that requires comb+PPS must (1) enable their generation and
(2) look for them in the captured signal, and it MUST FAIL LOUDLY if they are not there.

WHY BOTH HALVES.  Each was violated on the same night, separately.

  * Not armed.  `SDP1` read function NONE and the analysis did not error: it fitted ATSC
    payload structure and returned comb spacings of 28.0-29.9 kHz against a declared 32.0.
    A constant like COMB = 32000 in a script is a CLAIM ABOUT HARDWARE STATE and nothing
    checked it against the pin.
  * Armed and still absent.  With `SDP1` confirmed at function PEROUT/32 kHz, four captures
    showed on-grid/mid-grid of +29..+33 dB -- which was reported as "the comb is there" and
    was the ATSC PILOT.  Notching the eight strongest carriers dropped it to +1.6..+2.6 dB.
    An armed pin is not a signal in the RF path; a cable is also part of the claim.

So arming is not sufficient and neither is a journal entry: a PEROUT period cannot be read
back from the part, and a log records the invocation rather than the outcome. **The capture is
the only thing that settles it**, which is why the check lives here and not in the arming tool.

WHAT "LOUDLY" MEANS HERE.  Raise, name which signal is missing, give the measured number and
the threshold it failed, and do not return a degraded result.  A run that silently proceeds
without its reference produces plausible numbers with nothing to check them against -- which is
this project's most repeated failure, and the reason three comb estimators were built in one
evening against a signal that was not present.
"""
import subprocess, sys
import numpy as np

COMB_MIN_DB = 8.0      # on-grid vs mid-grid, AFTER notching dominant carriers
PPS_MIN_SIGMA = 8.0    # pulse prominence over the envelope's own MAD


class SignalAbsent(RuntimeError):
    """A required reference signal is not in the capture. Never catch this to continue."""


def _notch_carriers(Pw, rate, n, k=8, width_hz=20e3):
    """Remove dominant SINGLE carriers before any grid statistic.

    One strong carrier lands in a single phase bin of EVERY candidate fold, whatever the
    spacing, so it scores like a comb and scores every rival alike. Measured: an un-notched
    ATSC pilot gave 8/12.5/16/32/64/100 kHz all within 0.5 dB of each other."""
    w = max(int(width_hz / (rate / n)), 8)
    for _ in range(k):
        i = int(np.argmax(Pw))
        Pw[(np.arange(i - w, i + w + 1)) % n] = np.median(Pw)
    return Pw


def comb_grid_db(x, rate, comb_hz):
    """On-grid vs MID-grid power in dB -- duty-independent, and blind to the comb's phase.

    Mid-grid points are empty BY CONSTRUCTION whatever the duty cycle, which is why this
    replaces the odd-vs-even discriminant (even/odd = |tan(pi*n*e)| is unbounded and says
    nothing at high harmonic number)."""
    per = int(round(rate / comb_hz))
    if abs(rate / comb_hz - per) > 1e-9:
        raise ValueError(f"rate/comb = {rate/comb_hz} must be an integer for an exact fold")
    spb = 1 << int(np.floor(np.log2(x.size / per)))
    n = per * spb
    X = np.fft.fft(x[:n] * np.hanning(n))
    Pw = _notch_carriers(X.real.astype(np.float64)**2 + X.imag.astype(np.float64)**2, rate, n)
    fold = Pw[:n].reshape(per, spb).mean(axis=0)
    on = int(np.argmax(fold))
    return float(10.0 * np.log10(fold[on] / fold[(on + spb // 2) % spb] + 1e-30))


def pps_sigma(x, rate, decim=64, tol_ppm=200.0):
    """Prominence of a 1 Hz pulse train in the envelope, in units of the envelope's own MAD.

    Needs >= ~2.5 s so at least two pulses are present: the test is not "there is a big spike"
    (a burst of interference is also a big spike) but "there are spikes ONE SECOND APART to
    within the dongle's ppm", which interference does not do."""
    e = np.abs(x).astype(np.float64) ** 2
    m = (e.size // decim) * decim
    e = e[:m].reshape(-1, decim).mean(axis=1)
    r = rate / decim
    if e.size < 2.4 * r:
        raise ValueError(f"need >= 2.4 s for a PPS check, got {e.size/r:.2f} s")
    base = np.median(e)
    mad = np.median(np.abs(e - base)) or 1e-30
    z = (e - base) / (1.4826 * mad)
    lag = int(round(r))
    w = max(int(lag * tol_ppm * 1e-6), 2)
    # Pair up: for the strongest sample, is there another ~1 s away?
    i = int(np.argmax(z))
    best = 0.0
    for s in (+1, -1):
        j0 = i + s * lag
        for j in range(max(j0 - w, 0), min(j0 + w + 1, z.size)):
            best = max(best, min(z[i], z[j]))
    return float(best)


def arm(dev, pin, chan, freq, sdpout="sdpout.py", sudo=True):
    """Arm one PEROUT via sdpout.py -- which refuses frequencies the part cannot emit."""
    cmd = (["sudo"] if sudo else []) + [sys.executable, sdpout, dev, "perout",
                                        "--pin", str(pin), "--chan", str(chan),
                                        "--freq", str(int(freq)), "--align"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise SignalAbsent(f"arming pin {pin} at {freq} Hz FAILED:\n{p.stdout}{p.stderr}")
    return p.stdout


def require_comb_pps(capture, rate, comb_hz=32000.0, need_comb=True, need_pps=True,
                     comb_min_db=COMB_MIN_DB, pps_min_sigma=PPS_MIN_SIGMA):
    """Prove the references are IN THE CAPTURE. `capture` is a zero-argument callable.

    Call this AFTER arming and BEFORE the run. Raises SignalAbsent naming what is missing."""
    x = capture()
    report, missing = {}, []
    if need_comb:
        d = comb_grid_db(x, rate, comb_hz)
        report["comb_grid_db"] = d
        if d < comb_min_db:
            missing.append(f"COMB at {comb_hz/1000:g} kHz: on-grid vs mid-grid {d:+.2f} dB "
                           f"< {comb_min_db:.1f} dB required (carriers notched first)")
    if need_pps:
        s = pps_sigma(x, rate)
        report["pps_sigma"] = s
        if s < pps_min_sigma:
            missing.append(f"PPS: paired-pulse prominence {s:.1f} sigma "
                           f"< {pps_min_sigma:.1f} required")
    if missing:
        raise SignalAbsent(
            "REFUSING TO RUN -- required reference signal(s) not present in the capture:\n  "
            + "\n  ".join(missing)
            + "\n  The pin being armed is not evidence: check that the injector is wired into"
              "\n  the RF path, and that its pad is not burying the signal.")
    return report


def _selftest():
    rate = 2.4e6
    nsamp = int(rate * 3.0)
    t = np.arange(nsamp) / rate
    rng = np.random.default_rng(1)

    def build(comb=True, pps=True, payload=True, pilot=True):
        x = (0.05 * (rng.standard_normal(nsamp) + 1j * rng.standard_normal(nsamp))).astype(np.complex64)
        if payload:                                   # an occupied ATSC channel
            x += (0.30 * (rng.standard_normal(nsamp) + 1j * rng.standard_normal(nsamp))).astype(np.complex64)
        if pilot:                                     # the thing that faked a comb
            x += (0.9 * np.exp(2j * np.pi * -0.9e6 * t)).astype(np.complex64)
        if comb:
            for k in range(-37, 38):
                x += (0.02 * np.exp(2j * np.pi * (k * 32000.0 + 4000.0) * t)).astype(np.complex64)
        if pps:
            for s in range(3):
                i = int(s * rate + 0.12 * rate)
                x[i:i + 60] += 6.0
        return x

    ok = require_comb_pps(lambda: build(), rate)
    print(f"  both present      -> comb {ok['comb_grid_db']:+6.2f} dB, pps {ok['pps_sigma']:6.1f} sigma  PASS")
    for kw, want in ((dict(comb=False), "COMB"), (dict(pps=False), "PPS"),
                     (dict(comb=False, pps=False), "COMB")):
        try:
            require_comb_pps(lambda: build(**kw), rate)
        except SignalAbsent as e:
            assert want in str(e), str(e)
            print(f"  missing {want:<4}      -> refused, naming it{'':13s}PASS")
        else:
            raise AssertionError(f"{kw} was accepted -- the guard does not guard")

    # THE NEGATIVE CONTROL THAT MATTERS: a real capture with the pilot and NO comb must fail.
    # Without this the test only proves the detector says yes to a comb, not that it says no
    # to the ATSC pilot -- which is exactly the mistake this file exists to prevent.
    x = build(comb=False, pps=False)
    d = comb_grid_db(x, rate, 32000.0)
    assert d < COMB_MIN_DB, f"pilot alone scored {d:+.2f} dB as a comb -- notching failed"
    print(f"  pilot, no comb    -> scores {d:+6.2f} dB, below the {COMB_MIN_DB:.0f} dB bar   PASS")
    print("selftest OK -- arms nothing, proves both directions")


if __name__ == "__main__":
    _selftest()
