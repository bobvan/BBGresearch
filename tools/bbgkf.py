#!/usr/bin/env python3
"""bbgkf -- multi-arm Kalman filter: one clock, one EXTINT arm, N signal-of-opportunity arms.

THE POINT OF THE ARCHITECTURE.  A BBG clock must keep time when GNSS goes away.  It does
that by having been watching broadcast transmitters all along, so that when the GNSS arm
falls silent the others carry the estimate.  The filter is where "all along" is made
precise, because the thing that makes holdover work is not the SoOP measurement itself --
it is the per-arm CALIBRATION that can only be learned while GNSS is present.

STATE
    x = [ phase_ns, freq_ppb, b_1, ..., b_N ]

    phase_ns   our PHC's phase error against true time
    freq_ppb   our PHC's frequency error.  1 ppb == 1 ns/s exactly, so F is just
               [[1, T], [0, 1]] with no scaling -- a small mercy worth keeping.
    b_i        arm i's bias: its receiver delay, the transmitter's clock offset, and
               its ambiguity, lumped.  Slowly varying, not constant -- see Q_BIAS.

MEASUREMENTS
    EXTINT   z = phase + v            H = [1, 0, 0...]
    arm i    z = phase + b_i + v      H = [1, 0, ..1.., 0]

OBSERVABILITY -- THE LOAD-BEARING PROPERTY, AND THE REASON ARMS MUST BE WARM.
    With EXTINT present, phase is observed directly, so b_i = z_i - phase is observable
    and its covariance falls.  With EXTINT ABSENT, every remaining measurement sees only
    the SUM phase + b_i.  phase and b_i are then not separately observable -- the pair is
    degenerate, and no amount of SoOP data fixes it.

    So an arm spun up at the moment GNSS drops has an unobservable bias and contributes a
    confident wrong answer rather than no answer.  The filter handles this correctly only
    because Q_BIAS is small: during an outage the innovation is attributed almost entirely
    to phase/freq rather than to b, which is what "hold the calibration" means in KF terms.
    `demo` below exhibits this directly rather than asserting it.

WHAT TONIGHT'S MEASUREMENTS PUT INTO THIS FILE

  * R for EXTINT comes from the receiver's OWN accEst, not a constant.  The antenna-pull
    test (2026-09-20) showed the TIM-TM2 flags do not change by a single bit on a dead
    fix -- `timeBase == UTC and valid` is inert -- while accEst rises 30 -> 127 ns
    immediately and monotonically.  So the squelch is not a gate on a flag; it is a
    WEIGHT from a graded quantity, and it belongs in R.

  * It is a weight and not a gate for a second reason: on that bench, FOLLOWING a
    receiver that had lost its fix beat coasting by 20x (66 ns RMS vs 1306 ns), because
    the GNSS module has a TCXO and the NIC has a plain XO.  Whether to stop listening
    depends on which oscillator is better, so it is a comparison, not a safety property,
    and a filter expresses comparisons as relative variances.

  * Q comes from the i210's MEASURED free-run curve, not from a datasheet.  Bench-specific
    and deliberately so: these are commodity NIC crystals we would never ship, and the
    field oscillator's curve is the one that will matter.  See Q_* below.
"""
import math

NS_PER_PPB_S = 1.0          # 1 ppb == 1 ns/s

# --- process noise -----------------------------------------------------------------
# From the 62-minute open-loop TICC measurement of the i210 PHC, 2026-09-20.  The curve
# rises ~tau^1.2 above 8 s -- between flicker and random-walk FM, which is what a plain
# crystal looks like.  These are the two-state clock terms; see the measurement record.
# CAVEAT carried deliberately: that window inherited ~10 ppb from a poorly converged arm,
# so the SHAPE is sound and the early-tau absolutes are soft.
# CORRECTED 2026-09-20 by VALIDATION AGAINST THE REAL COAST.  The first values here
# (Q_PHASE 0.7^2, Q_FREQ 0.35^2) came from an NNLS power-law fit that I had already
# noted fit the data poorly -- and using them, the filter covered the real open-loop
# drift only 14% of the time where 68% is expected, under-predicting the 300 s error
# by 5.6x in sigma.  An OVERCONFIDENT filter is the dangerous direction: it under-
# weights new measurements and, in holdover, reports a tight uncertainty while being
# badly wrong.  That is a confident wrong answer, which is worse than no answer.
#
# Two independent routes now agree, which is why this value is trusted and the last
# one was not:
#   (a) measured free-run ADEV, via sigma_y^2(tau) = q2*tau/3 for random-walk FM:
#         tau=64s -> 3.76    tau=128s -> 2.45    tau=256s -> 1.81  ppb^2/s
#   (b) empirical coverage on the real 300 s TICC-measured coast:
#         Q_FREQ 1.81 -> 53%   3.00 -> 64%   6.00 -> 75%   (target ~68%)
# 3.0 sits inside the ADEV range and gives 64% coverage.
#
# CAVEATS, both real: this is ONE 300 s realisation, so the coverage curve is soft;
# and the free-run window it came from inherited ~10 ppb from a poorly converged arm.
# Treat as good to a factor of ~2, and re-derive on the FIELD oscillator -- these are
# commodity NIC crystals we would never ship.
Q_PHASE = 0.7**2            # ns^2 per second   (white FM -> random walk in phase)
Q_FREQ  = 3.0               # ppb^2 per second  (RWFM   -> random walk in frequency)

# Arm bias process noise.  SMALL BY DESIGN and the most consequential constant here.
# It is what makes the filter hold a calibration through an outage instead of letting the
# bias absorb clock drift.  Too large and holdover silently fails: b_i chases the drift,
# the innovations stay small, every health check passes, and the clock walks.  That is the
# same shape as the servo following a degraded receiver while TM2 read near zero.
Q_BIAS = 0.02**2            # ns^2 per second


class Arm:
    """One measurement source.  `bias` False for the arm that DEFINES phase (EXTINT)."""
    def __init__(self, name, sigma_ns, bias=True):
        self.name, self.sigma_ns, self.bias = name, float(sigma_ns), bool(bias)


class BBGKalman:
    def __init__(self, arms, phase0=0.0, freq0=0.0):
        self.arms = list(arms)
        self.bias_index = {}
        n = 2
        for a in self.arms:
            if a.bias:
                self.bias_index[a.name] = n; n += 1
        self.n = n
        self.x = [0.0]*n
        self.x[0], self.x[1] = float(phase0), float(freq0)
        # Phase/freq start uncertain; biases start VERY uncertain -- we know nothing about
        # an arm's delay until GNSS has taught us, and saying so is the honest prior.
        self.P = [[0.0]*n for _ in range(n)]
        self.P[0][0] = 1e6
        self.P[1][1] = 1e4
        for i in self.bias_index.values():
            self.P[i][i] = 1e8

    def predict(self, T=1.0):
        x, P, n = self.x, self.P, self.n
        x[0] += x[1]*T*NS_PER_PPB_S
        # P = F P F' + Q, with F = I except F[0][1] = T
        for r in range(n):
            P[r][0] += P[r][1]*T
        for c in range(n):
            P[0][c] += P[1][c]*T
        P[0][0] += Q_PHASE*T + Q_FREQ*T**3/3.0
        P[0][1] += Q_FREQ*T*T/2.0
        P[1][0] += Q_FREQ*T*T/2.0
        P[1][1] += Q_FREQ*T
        for i in self.bias_index.values():
            P[i][i] += Q_BIAS*T

    def update(self, arm_name, z_ns, sigma_ns=None):
        """Fold in one measurement.  Returns (innovation, innovation_sigma)."""
        arm = next(a for a in self.arms if a.name == arm_name)
        R = (float(sigma_ns) if sigma_ns is not None else arm.sigma_ns)**2
        n, x, P = self.n, self.x, self.P
        H = [0.0]*n
        H[0] = 1.0
        if arm.bias:
            H[self.bias_index[arm_name]] = 1.0
        PH = [sum(P[r][c]*H[c] for c in range(n)) for r in range(n)]
        S  = sum(H[r]*PH[r] for r in range(n)) + R
        K  = [PH[r]/S for r in range(n)]
        y  = float(z_ns) - sum(H[c]*x[c] for c in range(n))
        for r in range(n):
            x[r] += K[r]*y
        # Joseph-form would be sturdier; symmetric (I-KH)P plus a symmetry sweep is
        # adequate here and much easier to read.
        KH = [[K[r]*H[c] for c in range(n)] for r in range(n)]
        newP = [[P[r][c] - sum(KH[r][k]*P[k][c] for k in range(n)) for c in range(n)]
                for r in range(n)]
        for r in range(n):
            for c in range(r, n):
                v = 0.5*(newP[r][c] + newP[c][r])
                newP[r][c] = newP[c][r] = v
        self.P = newP
        return y, math.sqrt(S)

    # ---- readouts -----------------------------------------------------------------
    @property
    def phase(self): return self.x[0]
    @property
    def freq(self):  return self.x[1]
    def bias(self, name):     return self.x[self.bias_index[name]]
    def bias_sd(self, name):
        i = self.bias_index[name]; return math.sqrt(max(self.P[i][i], 0.0))
    @property
    def phase_sd(self): return math.sqrt(max(self.P[0][0], 0.0))
    @property
    def freq_sd(self):  return math.sqrt(max(self.P[1][1], 0.0))


def accest_to_sigma(acc_ns, floor_ns=2.19):
    """Turn the receiver's own accuracy estimate into an R.

    MEASURED 2026-09-20: TM2 per-sample noise is 2.19 ns with a good fix, where accEst
    reads ~30 ns.  accEst is therefore not calibrated as a sigma -- it is a monotonic
    health indicator.  Scaling it against its own good-fix value and flooring at the
    measured noise keeps the RATIO honest without pretending the units are.

    This is why the arm degrades smoothly instead of being cut off: during the antenna
    pull accEst went 30 -> 127 ns, which de-weights the arm by ~4x rather than silencing
    it -- and following that degraded arm still beat coasting by 20x on this hardware.
    """
    return max(floor_ns, floor_ns * (float(acc_ns) / 30.0))


# ---------------------------------------------------------------------------------
# demo -- exhibit the observability property rather than asserting it
# ---------------------------------------------------------------------------------
def _demo(seed=7, warm_s=1200, out_s=600):
    """Run a clock through GNSS-present then GNSS-absent and show what holds it up.

    Truth model: the PHC's frequency random-walks (the measured i210 behaviour), each
    SoOP arm has a fixed unknown bias and its own noise.  Nothing here tells the filter
    any bias -- it must learn them from EXTINT, which is the entire point.
    """
    import random
    rng = random.Random(seed)
    arms = [Arm("extint", 2.19, bias=False),
            Arm("atsc26", 1.0), Arm("atsc22", 2.5)]
    TRUE_BIAS = {"atsc26": -137.0, "atsc22": +412.0}      # ns, unknown to the filter

    kf = BBGKalman(arms)
    # The control: an IDENTICAL filter with no SoOP arms.  During the outage it has no
    # measurements at all and must predict open loop.  (An earlier version of this demo
    # compared against a "free-running clock" built from the same random draws as truth,
    # which made it truth by construction and printed a meaningless 0.0x.)
    solo = BBGKalman([Arm("extint", 2.19, bias=False)])
    t_phase, t_freq = 0.0, 0.0
    log = []
    for t in range(warm_s + out_s):
        gnss = t < warm_s
        # --- truth advances (same random draws drive both clocks) ---
        t_freq += rng.gauss(0.0, math.sqrt(Q_FREQ))
        t_phase += t_freq
        kf.predict(1.0); solo.predict(1.0)
        if gnss:
            z = t_phase + rng.gauss(0, 2.19)
            kf.update("extint", z, accest_to_sigma(30.0))
            solo.update("extint", z, accest_to_sigma(30.0))
        for a in arms:
            if not a.bias:
                continue
            kf.update(a.name, t_phase + TRUE_BIAS[a.name] + rng.gauss(0, a.sigma_ns))
        log.append((t, gnss, t_phase, kf.phase, solo.phase,
                    {k: kf.bias(k) for k in TRUE_BIAS},
                    {k: kf.bias_sd(k) for k in TRUE_BIAS}))

    def at(i): return log[i]
    print(f"  arms: extint(2.19 ns) + atsc26(1.0) + atsc22(2.5);  "
          f"warm {warm_s} s, outage {out_s} s")
    print(f"\n  BIAS LEARNING -- the filter is told nothing; it must infer these from EXTINT")
    print(f"  {'arm':>8} {'true':>9} {'@end warm':>11} {'err':>8} {'sd@warm':>9} {'sd@end':>9}")
    for k, v in TRUE_BIAS.items():
        est_w, sd_w = at(warm_s-1)[5][k], at(warm_s-1)[6][k]
        sd_e = at(-1)[6][k]
        print(f"  {k:>8} {v:>+9.1f} {est_w:>+11.2f} {est_w-v:>+8.2f} {sd_w:>9.3f} {sd_e:>9.3f}")

    print(f"\n  OBSERVABILITY -- bias sd should FALL under GNSS and go FLAT without it")
    for k in TRUE_BIAS:
        a = at(warm_s//4)[6][k]; b = at(warm_s-1)[6][k]; c = at(-1)[6][k]
        print(f"  {k:>8}  sd {a:7.3f} (warm 25%) -> {b:7.3f} (warm end) -> {c:7.3f} (outage end)"
              f"   outage growth {c-b:+.3f} ns")

    print(f"\n  HOLDOVER -- |estimation error| during the outage.")
    print(f"  Both filters lose EXTINT at the same instant; only one has SoOP arms.")
    print(f"  {'t into outage':>14} {'with SoOP':>10} {'EXTINT only':>12} {'ratio':>8}")
    for m in (60, 180, 300, 600):
        if warm_s + m - 1 >= len(log): continue
        _, _, tp, kp, sp, _, _ = at(warm_s + m - 1)
        kerr, serr = abs(kp-tp), abs(sp-tp)
        print(f"  {m:>13}s {kerr:>10.1f} {serr:>12.1f} {serr/max(kerr,1e-9):>7.1f}x")
    return log



# ---------------------------------------------------------------------------------
# warmup -- how long must a BBG clock see the sky before an arm is worth having?
# ---------------------------------------------------------------------------------
def _warmup(seeds=40, out_s=300, warms=(60, 300, 900, 1800, 3600, 7200),
            q_bias_list=(0.005**2, 0.02**2, 0.10**2), arm_sigma=1.0, verbose=True):
    """Sweep GNSS-present duration and report the holdover error it buys.

    THE DESIGN QUESTION THIS ANSWERS.  A BBG clock sited indoors, or one whose GNSS has
    just dropped, holds over on arms whose biases were learned earlier.  "Earlier" has a
    price: until an arm's bias is learned, the arm contributes a confident wrong answer.
    So a deployed clock needs a stated minimum sky time before its holdover claim means
    anything, and a clock that has never seen the sky has no holdover claim at all.

    WHAT IS MEASURED HERE AND WHAT IS ASSUMED.  The clock's Q is measured (see Q_FREQ).
    The arm noise is measured for the classes we have (ATSC pilot ~1 ns, AM worse).
    **Q_BIAS IS NOT MEASURED.**  It is the rate at which an arm's receiver delay,
    transmitter clock offset and ambiguity wander, and nothing on this bench has yet
    watched one arm long enough to bound it.  It is also the constant the answer is most
    sensitive to, which is why this sweeps it rather than picking one -- the spread across
    the q_bias column IS the uncertainty in the answer, and it is not small.

    Reported as a MEDIAN over seeds.  A single realisation of a random walk says almost
    nothing, and reporting one is how Q came to be 5.6x overconfident the first time.
    """
    import random, statistics
    global Q_BIAS
    q_saved = Q_BIAS
    rows = []
    try:
        for qb in q_bias_list:
            Q_BIAS = qb
            for warm in warms:
                errs, sds, coasts = [], [], []
                for sd_i in range(seeds):
                    rng = random.Random(1000 + sd_i)
                    arms = [Arm("extint", 2.19, bias=False), Arm("soop", arm_sigma)]
                    kf = BBGKalman(arms)
                    # The control, and the only thing that makes the numbers mean
                    # anything: an identical clock with NO arm, coasting open loop on
                    # the same random draws.  Without it "0.5 ns" is unreadable.
                    solo = BBGKalman([Arm("extint", 2.19, bias=False)])
                    TRUE_B = 137.0
                    t_phase = t_freq = 0.0
                    for t in range(warm + out_s):
                        t_freq += rng.gauss(0.0, math.sqrt(Q_FREQ))
                        t_phase += t_freq
                        kf.predict(1.0); solo.predict(1.0)
                        if t < warm:
                            z_e = t_phase + rng.gauss(0, 2.19)
                            kf.update("extint", z_e, accest_to_sigma(30.0))
                            solo.update("extint", z_e, accest_to_sigma(30.0))
                        kf.update("soop", t_phase + TRUE_B + rng.gauss(0, arm_sigma))
                        if t == warm - 1:
                            sds.append(kf.bias_sd("soop"))
                    errs.append(abs(kf.phase - t_phase))
                    coasts.append(abs(solo.phase - t_phase))
                rows.append((qb, warm, statistics.median(sds), statistics.median(errs),
                             sorted(errs)[int(0.9*len(errs))],
                             statistics.median(coasts)))
    finally:
        Q_BIAS = q_saved

    if verbose:
        print(f"  one SoOP arm at {arm_sigma} ns, EXTINT at 2.19 ns, 1 Hz, "
              f"{out_s} s outage, median of {seeds} seeds")
        print(f"  Q_BIAS is an ASSUMPTION, not a measurement -- the spread down the "
              f"table is the honest uncertainty\n")
        print(f"  {'Q_BIAS sd':>10} {'sky time':>9} {'bias sd learned':>16} "
              f"{'holdover err':>13} {'p90':>8} {'NO-ARM coast':>13} {'gain':>7}")
        last_q = None
        for qb, warm, bsd, med, p90, coast in rows:
            qs = f"{math.sqrt(qb):.3f}" if qb != last_q else ""
            last_q = qb
            print(f"  {qs:>10} {warm:>8}s {bsd:>15.2f}n {med:>12.1f}n {p90:>7.1f}n"
                  f" {coast:>12.0f}n {coast/max(med,1e-9):>6.0f}x")
    return rows


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "demo":
        _demo()
    elif cmd == "warmup":
        _warmup()
    else:
        print(__doc__.strip().split("\n")[0])
        print("usage: bbgkf.py demo | warmup")
