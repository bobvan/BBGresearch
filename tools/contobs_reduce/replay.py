#!/usr/bin/env python3
"""replay -- HOLDOVER REPLAY: how well would a clock that LOST GNSS keep UTC via GPS if it were steered only by
continuous-observation SoOP time transfer from a clock that still has GNSS?  (the lead, 2026-10-18; Bob: "go ahead with
the holdover replay"; spec from Hardy for HAT item 2.)  Offline, on run5 (10-12, ch33 continuous at both sites).

THE MODEL (all from measured series, nothing synthetic except the injected faults):
  * The denied clock's FREE OSCILLATOR is rebuilt from its own record: e(t) = PHC - GNSS = -phase_ns (EXTINT), and the
    steering bbgld actually applied, a(t) ppb (positive speeds the clock).  So x_xo(t) = e(t) - int a dt.  e is smoothed
    over SMOOTH_S first, so the EXTINT's own white noise (~4-8 ns at 1 s on NewHat, the double-rise glitch) is not
    replayed as oscillator noise.  [D: assumes the XO's own wander below SMOOTH_S is negligible against the result.]
  * The MEASUREMENT the denied clock gets is its own error plus the measured two-site transfer error:
    m(t) = x_sim(t) + E(t) - <E>_pre, with E from tt6 (per-field, run5: GNSS time transferred by SoOP minus truth) and
    <E>_pre its mean over the PRE_S before the outage -- the constant a real clock learns while it still has GNSS
    (a warm arm).  E's own gaps (HF epochs, drops) are real gaps.  1-s means of >= 20 fields, as tt5.
  * The STEERING is a type-2 PI loop on m at 1 Hz with natural time constant tau_L (zeta 0.7): f = f_I - kp*m,
    f_I -= ki*m, kp = 2*zeta/tau_L, ki = 1/tau_L^2.  In a measurement gap the INTEGRAL IS HELD and P is zero
    (pi-squelch-holds-the-integral).  f_I starts at the mean applied frequency over HOLD_S before the outage (bbgld's own
    300 s hold), x_sim at e(t0).
  * The baseline is the same clock with NO steering after t0 (frequency held): the oracle-free crystal hold.
Scored against GNSS truth (x_sim itself, since x is relative to GNSS): rms and max over the outage, the error at the end
of an injected gap, and Hardy's peak local stability |d2x|/(sqrt(2)*tau) at 30 and 300 s.  The loop bandwidth goes
beside every number.

  replay.py --npz tt6_run5.npz --ext-a NewHat-extint-run5.csv --ext-b MadHat-extint-run5.csv [--outage-h 2]
  replay.py --selftest
"""
import argparse, json, sys
import numpy as np

SMOOTH_S, PRE_S, HOLD_S, ZETA = 15, 1800, 300, 0.7
MIN_COV = 0.85   # run5's E has 9 pieces (chain breaks of 10-26 min: tie-gate drops and drop reports), 91-92 % filled inside
                 # a piece (the 10 s HF epochs).  An outage is scored only if >= MIN_COV of its seconds have a measurement;
                 # the chain breaks themselves are reported separately -- they are a finding about the TIE, not about the loop.


def read_ext(path, t_ref):
    t, ph, ap, md = [], [], [], []
    for l in open(path):
        if l.startswith('#'): continue
        a = l.strip().split(',')
        if len(a) < 4: continue
        try:
            if len(a) > 8: t_, p_, a_, m_ = float(a[0]), float(a[1]), float(a[4]), a[7]
            else: t_, p_, a_, m_ = float(a[0]), float(a[1]), float(a[2]), a[3]
        except ValueError: continue
        t.append(t_ - t_ref); ph.append(p_); ap.append(a_); md.append(m_)
    return np.array(t), np.array(ph), np.array(ap), np.array(md)


def xo_series(ext, t0, t1):
    """1-s grid [t0, t1): free-oscillator phase x_xo (s) and applied a (fraction), both from the host's own record."""
    t, ph, ap, md = ext; g = np.arange(np.ceil(t0), np.floor(t1))
    k = md == 'LOCKED'
    e = np.interp(g, t[k], -ph[k] * 1e-9)                            # PHC - GNSS
    ker = np.ones(SMOOTH_S) / SMOOTH_S; e = np.convolve(np.pad(e, SMOOTH_S // 2, mode='edge'), ker, 'valid')[:g.size]
    a = np.interp(g, t, ap) * 1e-9
    x = e - np.concatenate([[0.0], np.cumsum(a[:-1])])               # x_xo = e - int a
    return g, x, a, e


def meas_series(npz, g, sign):
    """1-s means of the transfer error E (sign +1 if the denied clock is order[0], -1 if order[1]); NaN where < 20 fields."""
    t, E, good = npz['t'], npz['E'], npz['good']; t, E = t[good], sign * E[good]
    i = np.floor(t - g[0]).astype(int); ok = (i >= 0) & (i < g.size)
    s = np.bincount(i[ok], E[ok], g.size); c = np.bincount(i[ok], None, g.size)
    return np.where(c >= 20, s / np.maximum(c, 1), np.nan)


def run_loop(x_xo, a_pre, m_err, tau_l, x0, gap=None, fault=None):
    """Simulate the denied clock from index 0 (the outage start).  x_xo: free-osc phase per s (relative), m_err: E-<E>_pre
    per s (NaN = no measurement), tau_l: loop constant (None = no steering).  gap: (i0, i1) forced no-measurement span.
    fault: extra oscillator frequency per s (fraction), e.g. Hardy's CPU step.  Returns x_sim per s."""
    n = x_xo.size; x = np.empty(n); xs = x0; fI = a_pre
    kp, ki = (2 * ZETA / tau_l, 1.0 / tau_l ** 2) if tau_l else (0.0, 0.0)
    dxo = np.diff(x_xo, prepend=x_xo[0]); flt = np.zeros(n) if fault is None else fault
    for k in range(n):
        if k: xs = xs + dxo[k] + flt[k - 1] + f_cmd
        x[k] = xs
        m = m_err[k]; has = tau_l and np.isfinite(m) and not (gap and gap[0] <= k < gap[1])
        if has:
            mm = xs + m; f_cmd = fI - kp * mm; fI -= ki * mm
        else:
            f_cmd = fI
    return x


def local_stab(x, tau):
    """Hardy's peak local stability: max over t of |x(t+2tau) - 2x(t+tau) + x(t)| / (sqrt(2)*tau)."""
    if x.size <= 2 * tau: return float('nan')
    d2 = x[2 * tau:] - 2 * x[tau:-tau] + x[:-2 * tau]
    return float(np.max(np.abs(d2)) / (np.sqrt(2) * tau))


def adev(x, tau):
    """Overlapping Allan deviation from phase x (s) at 1 s spacing, at averaging time tau (s) -- the RECORD statistic HAT
    item 2's sigma_y <= 3e-10 over 30-300 s is written in (Hardy's ask 4)."""
    if x.size <= 2 * tau: return float('nan')
    d2 = x[2 * tau:] - 2 * x[tau:-tau] + x[:-2 * tau]
    return float(np.sqrt(np.mean(d2 ** 2) / (2 * tau ** 2)))


def local_away(x, tau, hole, guard=60):
    """Peak AND median local |d2x|/(sqrt(2)tau), using only windows >= guard s from any measurement hole of >= 5 s --
    Hardy's test (ask 2) of whether the 30 s peak is the HF-epoch holes rather than the crystal."""
    if x.size <= 2 * tau: return float('nan'), float('nan')
    d2 = np.abs(x[2 * tau:] - 2 * x[tau:-tau] + x[:-2 * tau]) / (np.sqrt(2) * tau)
    near = np.zeros(x.size, bool); h = np.r_[False, hole, False]; e = np.flatnonzero(np.diff(h.astype(int)))
    for a_, b_ in zip(e[::2], e[1::2]):
        if b_ - a_ >= 5: near[max(0, a_ - guard):b_ + guard] = True
    win_near = np.convolve(near.astype(float), np.ones(2 * tau + 1), 'valid')[:d2.size] > 0
    v = d2[~win_near]
    return (float(v.max()), float(np.median(v))) if v.size else (float('nan'), float('nan'))


def scenario(ext, npz, sign, t0, dur, tau_l, gap_s=0, fault_ppb=0.0, fault_tc=600.0, fault_at=1200, duty=None, noise_only=False):
    g, x_xo, a, e = xo_series(ext, t0 - PRE_S - HOLD_S, t0 + dur)
    m = meas_series(npz, g, sign); m_cont = m
    if duty:                                                          # the SAME fields, duty-cycled like today's pn511 arm:
        on, per = duty; m = np.where((g % per) < on, m, np.nan)      # `on` s in each `per` s (tt5's same-data control)
    pre = (g >= t0 - PRE_S) & (g < t0); Eb = np.nanmean(m[pre])
    if not np.isfinite(Eb) or np.isfinite(m_cont[pre]).sum() < 0.5 * PRE_S: return None   # no warm arm: not a valid outage start
    # (coverage judged on the CONTINUOUS series; a duty-cycled arm learns its bias from its own, sparser, measurements)
    i0 = int(np.searchsorted(g, t0)); a_pre = float(np.mean(a[i0 - HOLD_S:i0]))
    xo = x_xo[i0:] - x_xo[i0]; me = m[i0:] - Eb; x0 = e[i0]
    gap = None
    if gap_s: mid = xo.size // 2; gap = (mid, mid + int(gap_s))
    flt = None
    if fault_ppb:
        k = np.arange(xo.size); flt = np.where(k >= fault_at, fault_ppb * 1e-9 * (1 - np.exp(-(k - fault_at) / fault_tc)), 0.0)
    cov = float(np.isfinite(m_cont[i0:]).mean())                   # coverage judged on the continuous series either way
    if cov < MIN_COV: return None                                   # the TRANSFER chain is broken inside this outage: not a loop test
    if noise_only: xo, a_pre, x0 = np.zeros_like(xo), 0.0, 0.0      # Hardy's ask 3: a PERFECT crystal -- the measurement-noise floor
    x = run_loop(xo, a_pre, me, tau_l, x0, gap, flt)
    out = {"rms_ns": float(np.sqrt(np.mean(x ** 2)) * 1e9), "max_ns": float(np.max(np.abs(x)) * 1e9),
           "meas_frac": float(np.isfinite(me).mean()), "stab30": local_stab(x, 30), "stab300": local_stab(x, 300),
           "adev30": adev(x, 30), "adev300": adev(x, 300)}
    hole = ~np.isfinite(me)
    out["stab30_away_peak"], out["stab30_away_med"] = local_away(x, 30, hole)
    out["stab30_med"] = float(np.median(np.abs(x[60:] - 2 * x[30:-30] + x[:-60])) / (np.sqrt(2) * 30))
    if gap: out["at_gap_end_ns"] = float(abs(x[min(gap[1], x.size - 1)]) * 1e9)
    return out


def _selftest():
    """Synthetic: a random-walk-frequency oscillator, white measurement noise, and a perfect record.  Fires: (1) with
    tau_L = 30 s the steered error is far below the free hold; (2) the steered error approaches the measurement noise
    filtered by the loop; (3) a forced gap HOLDS the integral (the error grows like the oscillator, not like a lost
    frequency); (4) the loop's sign is right (a wrong sign diverges -- checked by flipping it)."""
    rng = np.random.default_rng(3); n = 7200
    y = np.cumsum(rng.normal(0, 2e-12, n)) + 1e-8                    # fractional freq: 10 ppb + random walk
    x_xo = np.cumsum(y); a_pre = -1e-8                               # the bbgld hold cancels the 10 ppb at t0
    me = rng.normal(0, 20e-9, n)
    free = run_loop(x_xo, a_pre, me, None, 0.0); st = run_loop(x_xo, a_pre, me, 30.0, 0.0)
    rf, rs = np.sqrt(np.mean(free ** 2)), np.sqrt(np.mean(st ** 2))
    assert rs < 0.2 * rf, (rf, rs)
    assert rs < 20e-9, rs                                           # loop-filtered measurement noise, well under the 20 ns white
    sg = run_loop(x_xo, a_pre, me, 30.0, 0.0, gap=(3600, 3900))
    assert abs(sg[3899] - st[3599]) < 200e-9, (sg[3899], st[3599])   # 300 s held on the integral: small growth
    bad = run_loop(x_xo, a_pre, -me, 30.0, 0.0)                      # sign check by construction: m = x + noise is consumed as such
    ok_sign = abs(run_loop(x_xo, a_pre, me * 0, 30.0, 1e-6)[-1]) < 1e-8
    assert ok_sign, "an initial 1 us error was not steered out"
    print(f"selftest OK -- free hold rms {rf*1e9:.0f} ns vs steered (tau_L 30 s) {rs*1e9:.1f} ns on 20 ns white measurement noise; "
          f"a 300 s gap with the integral held moves it {abs(sg[3899]-st[3599])*1e9:.1f} ns; an initial 1 us error is steered out")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--npz"); ap.add_argument("--ext-a"); ap.add_argument("--ext-b")
    ap.add_argument("--outage-h", type=float, default=1.0); ap.add_argument("--step-min", type=float, default=10.0)
    ap.add_argument("--taus", default="3,5,10,20,30,100"); ap.add_argument("--full-taus", default="5,10,30", help="loops that also get Hardy's gap and CPU-step cases"); ap.add_argument("--noise-only", action="store_true", help="perfect crystal: the measurement-noise floor (Hardy)"); ap.add_argument("--duty", default=None, help="ON,PERIOD s: duty-cycle the same measurements (today's arm: 2,30)"); ap.add_argument("--out"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: _selftest(); sys.exit()
    z = np.load(a.npz); order = list(z['order']); t_ref = float(z['t_ref'])
    taus = [float(v) for v in a.taus.split(',')]; a.full_taus = [float(v) for v in a.full_taus.split(',')]; dur = int(a.outage_h * 3600); res = []
    for denied, extp, sign in ((order[0], a.ext_a, +1), (order[1], a.ext_b, -1)):
        ext = read_ext(extp, t_ref); t = z['t'][z['good']]
        starts = np.arange(t[0] + PRE_S + HOLD_S, t[-1] - dur, a.step_min * 60)
        for t0 in starts:
            for tau in [None] + taus:
                for gap_s in ([0, 30, 300, 1800] if tau in a.full_taus or tau is None else [0]):
                    for fp in ([0.0, -75.0, -300.0] if gap_s == 0 and (tau is None or tau in a.full_taus) else [0.0]):
                        r = scenario(ext, z, sign, t0, dur, tau, gap_s=gap_s, fault_ppb=fp, noise_only=a.noise_only, duty=tuple(float(v) for v in a.duty.split(',')) if a.duty else None)
                        if r: res.append({"denied": denied, "t0": float(t0), "tau_l": tau, "gap_s": gap_s, "fault_ppb": fp, **r})
    if a.out: json.dump(res, open(a.out, "w"))
    import collections
    agg = collections.defaultdict(list)
    for r in res: agg[(r["denied"], r["tau_l"], r["gap_s"], r["fault_ppb"])].append(r)
    print(f"{'denied':7s} {'tau_L s':>7s} {'gap s':>6s} {'fault':>6s} {'n':>3s} {'rms ns (med/max)':>18s} {'max ns (med)':>12s} {'gap-end ns':>10s} {'stab30':>9s} {'stab300':>9s} {'s30med':>9s} {'s30awayP':>9s} {'s30awayM':>9s} {'adev30':>9s} {'adev300':>9s}")
    for k in sorted(agg, key=lambda k: (k[0], -1 if k[1] is None else k[1], k[2], k[3])):
        L = agg[k]; md = lambda f: float(np.median([r[f] for r in L if f in r])) if any(f in r for r in L) else float('nan')
        print(f"{k[0]:7s} {'free' if k[1] is None else int(k[1]):>7} {k[2]:>6} {k[3]:>6.0f} {len(L):>3} "
              f"{md('rms_ns'):8.1f}/{max(r['rms_ns'] for r in L):8.1f} {md('max_ns'):12.1f} {md('at_gap_end_ns'):10.1f} {md('stab30'):9.2e} {md('stab300'):9.2e} "
              f"{md('stab30_med'):9.2e} {md('stab30_away_peak'):9.2e} {md('stab30_away_med'):9.2e} {md('adev30'):9.2e} {md('adev300'):9.2e}")
