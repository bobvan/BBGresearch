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


Q_PATH = 0.001**2           # ns^2/s -- the local half of the bias is essentially STATIC

# TRANSMITTER RATE (2026-10-11).  An ATSC station's field timing runs at its OWN rate against GPS -- measured +92.8, +79.0
# (or -10.1, a second state) and +22.8 ns/s on ch19/24/33, the same at both FoB sites and steady to ~0.1 ns/s over hours.
# A bias arm with only a random-walk tx term cannot follow 20-90 ns/s: its innovations ramp until the gate refuses them,
# and the arm re-acquired every ~2 h at -85..-170 us (MadHat journal, 10-11).  An arm that declares rate=True gets a
# tx-rate state r: tx(t+T) = tx(t) + r*T, r a slow random walk (RATE_Q).  Observable only while EXTINT pins the phase --
# the same warm-arm rule as the bias.  RATE_Q from the 2 h-block rates on the locked spans (steady to ~0.1 ns/s per block):
# 1e-5 ppb^2/s is ~0.2 ns/s of growth per hour, generous on purpose (an overconfident rate is the dangerous direction).
RATE_Q = 1e-5               # (ns/s)^2 per second
RATE_PRIOR_SD = 150.0       # ns/s -- every rate seen so far is inside +-100


def _inv(A):
    """Gauss-Jordan inverse of a small square matrix (k <= a handful: one session's SigClocks)."""
    k = len(A); M = [list(map(float, A[i])) + [1.0 if i == j else 0.0 for j in range(k)] for i in range(k)]
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(M[r][c])); M[c], M[p] = M[p], M[c]
        d = M[c][c]
        if d == 0: raise ZeroDivisionError("singular innovation covariance")
        M[c] = [v / d for v in M[c]]
        for r in range(k):
            if r != c:
                f = M[r][c]; M[r] = [a - f * b for a, b in zip(M[r], M[c])]
    return [row[k:] for row in M]


class Arm:
    """One measurement source.  `bias` False for the arm that DEFINES phase (EXTINT).

    `tx_q_ns2_s` is the process noise on the TRANSMITTER half of this arm's bias, in
    ns^2 per second. It is a PER-ARM property because it is a property of that
    transmitter's oscillator, and it is what makes a bias go stale at a rate the signal
    chooses rather than one we assume. Default falls back to the global Q_BIAS.
    """
    def __init__(self, name, sigma_ns, bias=True, tx_q_ns2_s=None, rate=False, rate_q=None):
        self.name, self.sigma_ns, self.bias = name, float(sigma_ns), bool(bias)
        self.tx_q = Q_BIAS if tx_q_ns2_s is None else float(tx_q_ns2_s)
        self.rate = bool(rate) and self.bias               # a tx-rate state; see RATE_Q
        self.rate_q = RATE_Q if rate_q is None else float(rate_q)


GATE_SIGMAS = 5.0
PEER_MAX_NS = 2000.0      # a session item this far from its peers' median innovation is dropped (update_joint)


class GatedObservation(Exception):
    """An observation refused by the innovation gate: (arm, innovation_ns, innovation_sd_ns)."""


class BBGKalman:
    """State: [phase_ns, freq_ppb, tx_1..tx_N, path_1..path_N].

    THE BIAS IS SPLIT, AND THE SPLIT IS THE WHOLE POINT OF A NETWORK.

        b_i  =  tx_i  +  path_i
                 |         |
                 |         +-- propagation to US plus OUR receiver delay. Ours alone,
                 |             and essentially static once calibrated (Q_PATH).
                 +------------ the TRANSMITTER's clock offset. SHARED with every other
                               BBG clock watching the same transmitter, and drifting at
                               that transmitter's own rate (per-arm tx_q).

    A remote peer measures tx_i against THEIR GNSS. They cannot tell us path_i, so a
    remote report observes ONE TERM of the sum and not the sum.

    OBSERVABILITY, AND IT IS THE TIER BOUNDARY IN ONE SENTENCE: locally, tx_i and path_i
    appear only as their sum and are NOT separately observable -- the filter tracks the
    sum perfectly well and the split stays at its prior. The split becomes observable the
    moment a remote report arrives. So "remote GNSS" versus "remote holdover" is not a
    mode we switch, it is whether a state has become observable.
    """

    def __init__(self, arms, phase0=0.0, freq0=0.0):
        self.gated = {}                           # arm -> observations refused by the innovation gate
        self.gated_last = {}                      # arm -> the last refused innovation, ns
        self.arms = list(arms)
        self.tx_index, self.path_index = {}, {}
        n = 2
        for a in self.arms:
            if a.bias:
                self.tx_index[a.name] = n; n += 1
        for a in self.arms:
            if a.bias:
                self.path_index[a.name] = n; n += 1
        self.rate_index = {}                     # appended LAST, so arms without a rate keep their old layout
        for a in self.arms:
            if a.rate:
                self.rate_index[a.name] = n; n += 1
        self.bias_index = self.tx_index          # back-compat for existing callers
        self.n = n
        self.x = [0.0]*n
        self.x[0], self.x[1] = float(phase0), float(freq0)
        # Phase/freq start uncertain; biases start VERY uncertain -- we know nothing about
        # an arm's delay until GNSS has taught us, and saying so is the honest prior.
        self.P = [[0.0]*n for _ in range(n)]
        self.P[0][0] = 1e6
        self.P[1][1] = 1e4
        for i in self.tx_index.values():
            self.P[i][i] = 1e8
        for i in self.path_index.values():
            self.P[i][i] = 1e8
        for i in self.rate_index.values():
            self.P[i][i] = RATE_PRIOR_SD ** 2

    def _H_arm(self, H, name, a_):
        """The bias part of an observation row: tx + path at the observation's own time (rate arms: tx - r*age)."""
        H[self.tx_index[name]] = 1.0; H[self.path_index[name]] = 1.0
        if name in self.rate_index: H[self.rate_index[name]] = -a_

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
        for a in self.arms:                       # per-arm transmitter drift
            if a.bias:
                P[self.tx_index[a.name]][self.tx_index[a.name]] += a.tx_q*T
        for i in self.path_index.values():
            P[i][i] += Q_PATH*T
        for a in self.arms:                       # tx += r*T, r a slow random walk
            if a.rate:
                ti, ri, q = self.tx_index[a.name], self.rate_index[a.name], a.rate_q
                x[ti] += x[ri]*T
                for c in range(n): P[ti][c] += P[ri][c]*T
                for r in range(n): P[r][ti] += P[r][ri]*T
                P[ti][ti] += q*T**3/3.0; P[ti][ri] += q*T*T/2.0; P[ri][ti] += q*T*T/2.0; P[ri][ri] += q*T

    def reanchor(self, phase_ns, rate_ppb, sd_phase_ns, sd_rate_ppb):
        """Set phase and frequency from a direct measurement, leaving every bias state alone (2026-10-07).  For a SLEW:
        the PHC's frequency is being commanded tens of ppm away from its natural rate, which this model has no control
        input for, so its prediction would lag by up to the slew rate per second.  Biases are arm-minus-phase and stay
        valid; the cross-covariances between the clock and the biases are zeroed, because the clock state is now a
        measurement, not an estimate built from those arms."""
        n, x, P = self.n, self.x, self.P
        x[0], x[1] = float(phase_ns), float(rate_ppb)
        for i in range(n):
            for j in (0, 1):
                if i not in (0, 1):
                    P[i][j] = P[j][i] = 0.0
        P[0][0], P[1][1], P[0][1], P[1][0] = sd_phase_ns ** 2, sd_rate_ppb ** 2, 0.0, 0.0

    def innovation(self, arm_name, z_ns, age_s=0.0):
        """The innovation a measurement WOULD have -- z minus the predicted value, built with the same row as update() --
        WITHOUT touching the state.  For evidence only (bbgld's phase-move cross-check reads slew-refused observations
        this way, 2026-10-31); nothing here may feed back into x or P."""
        arm = next(a for a in self.arms if a.name == arm_name)
        a_ = max(0.0, float(age_s or 0.0))
        H = [0.0] * self.n; H[0] = 1.0; H[1] = -a_ * NS_PER_PPB_S
        if arm.bias:
            self._H_arm(H, arm_name, a_)
        return float(z_ns) - sum(H[c] * self.x[c] for c in range(self.n))

    def update(self, arm_name, z_ns, sigma_ns=None, age_s=0.0):
        """Fold in one measurement.  Returns (innovation, innovation_sigma).

        TIMESTAMPED OBSERVATIONS (2026-10-06): `age_s` is how long ago the measurement was TAKEN, relative to the state's
        current time.  For this clock model phase(t - a) = phase(t) - freq*a, so the row becomes H[1] = -a and the process
        noise accrued over a (white FM: Q_PHASE*a; random-walk FM: Q_FREQ*a^3/3) is added to R.  Exact for the linear
        phase/frequency model up to that noise; no history buffer, and out-of-order arrivals are fine.  Measured need:
        an arm delivering 25-40 s late on a clock free-running at 260 ns/s was read as a 10 us bias with age 0."""
        arm = next(a for a in self.arms if a.name == arm_name)
        R = (float(sigma_ns) if sigma_ns is not None else arm.sigma_ns)**2
        a_ = max(0.0, float(age_s or 0.0))
        R += Q_PHASE * a_ + Q_FREQ * a_ ** 3 / 3.0
        n, x, P = self.n, self.x, self.P
        H = [0.0]*n
        H[0] = 1.0
        H[1] = -a_ * NS_PER_PPB_S
        if arm.bias:
            self._H_arm(H, arm_name, a_)
        PH = [sum(P[r][c]*H[c] for c in range(n)) for r in range(n)]
        S  = sum(H[r]*PH[r] for r in range(n)) + R
        K  = [PH[r]/S for r in range(n)]
        y  = float(z_ns) - sum(H[c]*x[c] for c in range(n))
        # INNOVATION GATE for every arm but the phase-defining one (2026-10-06, measured on MadHat): one stray SDP2 edge,
        # taken as a 5 ns-sigma GNSSDO+ "PPS" while the clock free-ran ms away, yanked the KF phase by ~858 us, and a
        # SigNetCorr arm then read that phase.  An observation more than GATE_SIGMAS from its prediction is REFUSED.
        if arm.bias and abs(y) > GATE_SIGMAS * math.sqrt(S):
            self.gated[arm_name] = self.gated.get(arm_name, 0) + 1; self.gated_last[arm_name] = y
            raise GatedObservation(arm_name, y, math.sqrt(S))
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

    def reacquire(self, arm_name, shift_ns, sd_ns, rate_shift=0.0, rate_sd=None):
        """Move a bias arm's bias by `shift_ns` (absorbed in its transmitter half) and widen it to `sd_ns`: the escape from a
        bias that is WRONG and TIGHT, which the innovation gate would otherwise lock out forever.  Cross-covariances of the
        two bias states are zeroed (their old correlations described a bias that no longer holds).  A rate arm's rate is
        moved by `rate_shift` and widened to `rate_sd` too (a station that switched rate, as ch24 did on 10-08)."""
        ti, pi = self.tx_index[arm_name], self.path_index[arm_name]
        self.x[ti] += float(shift_ns)
        idx = [ti, pi]
        if arm_name in self.rate_index:
            ri = self.rate_index[arm_name]; idx.append(ri); self.x[ri] += float(rate_shift)
        for i in idx:
            for j in range(self.n):
                if j != i: self.P[i][j] = self.P[j][i] = 0.0
            w = (float(rate_sd if rate_sd is not None else RATE_PRIOR_SD) ** 2 if i not in (ti, pi) else float(sd_ns) ** 2 / 2.0)
            self.P[i][i] = max(self.P[i][i], w)

    def update_joint(self, items, shared_sd_ns=0.0):
        """Fold in SEVERAL measurements that share an error, as ONE update (2026-10-06).

        items: [(arm_name, z_ns, sigma_ns, age_s)].  The measurements share `shared_sd_ns` -- e.g. the three PN511 SigClocks
        of one session at one site share that session's epoch-fit error (~150 ns, measured) -- so
            R = diag(sigma_i^2 + own process noise) + shared^2 * 11'  + (process noise common to both ages).
        Folded in one at a time as independent they would be OVER-weighted: three channels with a 150 ns common error claim
        ~sigma/sqrt(3), while the common part does not average down at all.  Ages are as in update(): H[1] = -age."""
        if not items: return [], []
        n, x, P = self.n, self.x, self.P
        k = len(items)
        Hs, zs, ages, own = [], [], [], []
        for (name, z, sig, age) in items:
            arm = next(a for a in self.arms if a.name == name)
            a_ = max(0.0, float(age or 0.0))
            H = [0.0] * n; H[0] = 1.0; H[1] = -a_ * NS_PER_PPB_S
            if arm.bias:
                self._H_arm(H, name, a_)
            Hs.append(H); zs.append(float(z)); ages.append(a_)
            own.append((float(sig) if sig is not None else arm.sigma_ns) ** 2)
        # PEER CONSISTENCY, before the gate (2026-10-11, measured on MadHat): one SigClock's field count slipped by one field
        # (+5.93 us = T_field mod 15.625 us) while its session peers did not move.  With EXTINT up the gate caught it; in the
        # rolling shadow KFs a crystal burst had widened the phase sd to 1.26 us, so the 5-sigma gate let it through and three
        # shadows ran away together (+77 us).  An item more than PEER_MAX_NS from the MEDIAN of its session's innovations is
        # dropped whatever the gate's width: several arms seeing one clock do not disagree by microseconds.
        if k >= 3:
            v0 = [zs[i] - sum(Hs[i][c] * x[c] for c in range(n)) for i in range(k)]
            med = sorted(v0)[k // 2]
            out = [i for i in range(k) if abs(v0[i] - med) > PEER_MAX_NS]
            if out and len(out) < k - 1:
                for i in out:
                    self.gated[items[i][0]] = self.gated.get(items[i][0], 0) + 1; self.gated_last[items[i][0]] = v0[i]
                return self.update_joint([it for i, it in enumerate(items) if i not in out], shared_sd_ns)
        sh = float(shared_sd_ns or 0.0) ** 2
        R = [[(own[i] if i == j else 0.0) + sh + Q_PHASE * min(ages[i], ages[j]) + Q_FREQ * min(ages[i], ages[j]) ** 3 / 3.0
              for j in range(k)] for i in range(k)]
        PHt = [[sum(P[r][c] * Hs[j][c] for c in range(n)) for j in range(k)] for r in range(n)]       # n x k
        S = [[sum(Hs[i][r] * PHt[r][j] for r in range(n)) + R[i][j] for j in range(k)] for i in range(k)]
        v0 = [zs[i] - sum(Hs[i][c] * x[c] for c in range(n)) for i in range(k)]
        bad = [i for i in range(k) if abs(v0[i]) > GATE_SIGMAS * math.sqrt(S[i][i])]
        if bad:                                         # innovation gate, per item (see update()); refit without them
            for i in bad:
                self.gated[items[i][0]] = self.gated.get(items[i][0], 0) + 1; self.gated_last[items[i][0]] = v0[i]
            keep = [it for i, it in enumerate(items) if i not in bad]
            if not keep: raise GatedObservation(",".join(items[i][0] for i in bad), v0[bad[0]], math.sqrt(S[bad[0]][bad[0]]))
            return self.update_joint(keep, shared_sd_ns)
        Si = _inv(S)
        K = [[sum(PHt[r][m] * Si[m][j] for m in range(k)) for j in range(k)] for r in range(n)]       # n x k
        v = [zs[i] - sum(Hs[i][c] * x[c] for c in range(n)) for i in range(k)]
        for r in range(n):
            x[r] += sum(K[r][j] * v[j] for j in range(k))
        KH = [[sum(K[r][j] * Hs[j][c] for j in range(k)) for c in range(n)] for r in range(n)]
        newP = [[P[r][c] - sum(KH[r][m] * P[m][c] for m in range(n)) for c in range(n)] for r in range(n)]
        for r in range(n):
            for c in range(r, n):
                vv = 0.5 * (newP[r][c] + newP[c][r]); newP[r][c] = newP[c][r] = vv
        self.P = newP
        return v, [math.sqrt(S[i][i]) for i in range(k)]

    def observe_tx(self, arm_name, z_ns, sigma_ns):
        """A BIAS OBSERVATION: someone tells us this transmitter's clock offset.

        LOCAL  -- we have GNSS, so we computed tx_i + path_i ourselves; publishing it
                  lets peers who cannot see GNSS use this transmitter.
        REMOTE -- a peer with GNSS measured tx_i and sent it. H picks out tx_i ALONE,
                  because their path is not ours.

        This is the measurement that turns a frequency reference into a phase reference.
        Without it tx_i random-walks at the transmitter's rate and the arm decays to
        carrying rate only; with it tx_i stays pinned and the arm carries phase.
        """
        n, x, P = self.n, self.x, self.P
        H = [0.0]*n
        H[self.tx_index[arm_name]] = 1.0
        PH = [sum(P[r][c]*H[c] for c in range(n)) for r in range(n)]
        S  = sum(H[r]*PH[r] for r in range(n)) + float(sigma_ns)**2
        K  = [PH[r]/S for r in range(n)]
        y  = float(z_ns) - sum(H[c]*x[c] for c in range(n))
        for r in range(n):
            x[r] += K[r]*y
        KH = [[K[r]*H[c] for c in range(n)] for r in range(n)]
        newP = [[P[r][c] - sum(KH[r][k]*P[k][c] for k in range(n)) for c in range(n)]
                for r in range(n)]
        for r in range(n):
            for c in range(r, n):
                v = 0.5*(newP[r][c] + newP[c][r]); newP[r][c] = newP[c][r] = v
        self.P = newP
        return y, math.sqrt(S)

    # ---- readouts -----------------------------------------------------------------
    @property
    def phase(self): return self.x[0]
    @property
    def freq(self):  return self.x[1]
    def bias(self, name):
        """tx + path -- the total, which is what a local observation sees."""
        return self.x[self.tx_index[name]] + self.x[self.path_index[name]]

    def bias_sd(self, name):
        i, j = self.tx_index[name], self.path_index[name]
        v = self.P[i][i] + self.P[j][j] + 2*self.P[i][j]
        return math.sqrt(max(v, 0.0))

    def tx(self, name):    return self.x[self.tx_index[name]]
    def tx_sd(self, name):
        i = self.tx_index[name]; return math.sqrt(max(self.P[i][i], 0.0))
    def rate(self, name):
        i = self.rate_index.get(name); return None if i is None else self.x[i]
    def rate_sd(self, name):
        i = self.rate_index.get(name); return None if i is None else math.sqrt(max(self.P[i][i], 0.0))
    def path(self, name):  return self.x[self.path_index[name]]
    def path_sd(self, name):
        i = self.path_index[name]; return math.sqrt(max(self.P[i][i], 0.0))
    @property
    def phase_sd(self): return math.sqrt(max(self.P[0][0], 0.0))
    @property
    def freq_sd(self):  return math.sqrt(max(self.P[1][1], 0.0))


def _cov_update(P, n, H, R):
    """The covariance half of a Kalman update. Returns a NEW P.

    *** THIS IS WHY PRIORITISATION IS POSSIBLE AT ALL. *** P+ = (I-KH)P depends on H and R
    and NOT on the measurement value, so the uncertainty an observation will remove can be
    computed BEFORE taking it. The state update needs the number; the covariance update
    does not.
    """
    PH = [sum(P[r][c] * H[c] for c in range(n)) for r in range(n)]
    S = sum(H[r] * PH[r] for r in range(n)) + R
    K = [PH[r] / S for r in range(n)]
    KH = [[K[r] * H[c] for c in range(n)] for r in range(n)]
    out = [[P[r][c] - sum(KH[r][k] * P[k][c] for k in range(n)) for c in range(n)]
           for r in range(n)]
    for r in range(n):
        for c in range(r, n):
            v = 0.5 * (out[r][c] + out[c][r]); out[r][c] = out[c][r] = v
    return out


def _predict_cov(P, n, T, q_bias_idx, per_arm=None, rates=()):
    """rates: [(tx_idx, rate_idx, rate_q)] for rate arms -- the tx += r*T coupling, as BBGKalman.predict."""
    P = [row[:] for row in P]
    for r in range(n): P[r][0] += P[r][1] * T
    for c in range(n): P[0][c] += P[1][c] * T
    P[0][0] += Q_PHASE * T + Q_FREQ * T**3 / 3.0
    P[0][1] += Q_FREQ * T * T / 2.0
    P[1][0] += Q_FREQ * T * T / 2.0
    P[1][1] += Q_FREQ * T
    for i in q_bias_idx: P[i][i] += (per_arm or {}).get(i, Q_BIAS) * T
    for ti, ri, q in rates:
        for c in range(n): P[ti][c] += P[ri][c] * T
        for r in range(n): P[r][ti] += P[r][ri] * T
        P[ti][ti] += q * T**3 / 3.0; P[ti][ri] += q * T * T / 2.0; P[ri][ti] += q * T * T / 2.0; P[ri][ri] += q * T
    return P


def _rates(kf):
    return [(kf.tx_index[a.name], kf.rate_index[a.name], a.rate_q) for a in kf.arms if a.rate]


def holdover_phase_sd(kf, horizon_s, step_s=5.0, P=None):
    """Predicted phase sd `horizon_s` after EXTINT vanishes, SoOP arms still feeding.

    THIS IS THE OBJECTIVE, AND IT IS NOT GENERIC INFORMATION. A BBG clock exists to hold
    GNSS time when GNSS goes away, so an observation is worth what it does to the phase
    error we would deliver during an outage -- not what it does to the determinant of P.
    An observation that sharpens a bias we will never use scores zero here, correctly.
    """
    n = kf.n
    P = [row[:] for row in (kf.P if P is None else P)]
    bidx = list(kf.tx_index.values()) + list(kf.path_index.values())
    soop = [a for a in kf.arms if a.bias]
    qmap = {}
    for a in soop:
        qmap[kf.tx_index[a.name]] = a.tx_q
        qmap[kf.path_index[a.name]] = Q_PATH
    steps = max(1, int(round(horizon_s / step_s)))
    for _ in range(steps):
        P = _predict_cov(P, n, step_s, bidx, per_arm=qmap, rates=_rates(kf))
        for a in soop:                       # EXTINT is gone; these keep reporting
            H = [0.0] * n; H[0] = 1.0
            H[kf.tx_index[a.name]] = 1.0; H[kf.path_index[a.name]] = 1.0
            # k updates with the same H and no predict between them are EXACTLY one update at R/k.  Doing them one at a
            # time made this cost ~5x more, and at 11 bias arms (MadHat 2026-10-06) the repricing took seconds on a Pi.
            k = max(1, int(step_s))
            P = _cov_update(P, n, H, a.sigma_ns ** 2 / k)
    return math.sqrt(max(P[0][0], 0.0))


def prioritise(kf, candidates, horizon_s=300.0):
    """Rank candidate observations by how much they cut the HOLDOVER phase error.

    `candidates`: [{name, arm, sigma_ns, secs, n_updates}] -- `secs` is the SDR time it
    costs, which is what makes the ranking a schedulable quantity rather than a wish list.

    Returns rows with the holdover sd before and after, the bits of information gained
    (0.5*log2 of the variance ratio on phase), and value per second of radio time.

    *** WHAT THIS CANNOT PRICE, and it matters for Bob's own worked example. *** A band
    survey does not update the filter, so its covariance reduction is exactly zero and it
    ranks last here -- yet it may be the most valuable thing a new clock can do, because it
    changes WHICH ARMS EXIST to be observed later. That is option value, not information
    gain, and it needs a second currency. Ranking a survey at zero is this function being
    correct about a question it was not asked, which is worse than an error because it
    looks like an answer.
    """
    base = holdover_phase_sd(kf, horizon_s)
    n = kf.n
    rows = []
    for c in candidates:
        if c.get("kind") == "survey" or c["arm"] not in kf.bias_index:
            rows.append({**c, "before_ns": base, "after_ns": base, "gain_ns": 0.0,
                         "bits": 0.0, "per_s": 0.0,
                         "note": "not priced: does not update the filter"})
            continue
        P = [row[:] for row in kf.P]
        H = [0.0] * n; H[0] = 1.0
        H[kf.tx_index[c["arm"]]] = 1.0; H[kf.path_index[c["arm"]]] = 1.0
        for _ in range(int(c.get("n_updates", 1))):
            P = _cov_update(P, n, H, c["sigma_ns"] ** 2)
        after = holdover_phase_sd(kf, horizon_s, P=P)
        bits = 0.5 * math.log2(max(kf.P[0][0], 1e-30) / max(P[0][0], 1e-30))
        gain = base - after
        rows.append({**c, "before_ns": base, "after_ns": after, "gain_ns": gain,
                     "bits": bits, "per_s": gain / max(c.get("secs", 1.0), 1e-9),
                     "note": ""})
    rows.sort(key=lambda r: -r["per_s"])
    return rows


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


def _demo_network(seed=11):
    """Exhibit the three properties Bob asked about, rather than asserting them."""
    import random, statistics
    rng = random.Random(seed)

    # -- 1. OBSERVABILITY: the split is invisible locally and appears with the network --
    arms = [Arm("extint", 2.19, bias=False), Arm("ch26", 1.0, tx_q_ns2_s=0.05**2)]
    kf = BBGKalman(arms)
    TRUE_TX, TRUE_PATH = -137.0, +412.0
    tp = tf = 0.0
    for _ in range(600):
        tf += rng.gauss(0, math.sqrt(Q_FREQ)); tp += tf
        kf.predict(1.0)
        kf.update("extint", tp + rng.gauss(0, 2.19), accest_to_sigma(30.0))
        kf.update("ch26", tp + TRUE_TX + TRUE_PATH + rng.gauss(0, 1.0))
    print("  1. OBSERVABILITY -- local data alone cannot split tx from path")
    print(f"     true tx {TRUE_TX:+.1f}  path {TRUE_PATH:+.1f}  sum {TRUE_TX+TRUE_PATH:+.1f}")
    print(f"     after 600 s LOCAL only:  tx {kf.tx('ch26'):+8.1f} +-{kf.tx_sd('ch26'):8.1f}"
          f"   path {kf.path('ch26'):+8.1f} +-{kf.path_sd('ch26'):8.1f}"
          f"   SUM {kf.bias('ch26'):+7.2f} +-{kf.bias_sd('ch26'):.2f}")
    kf.observe_tx("ch26", TRUE_TX + rng.gauss(0, 2.0), 2.0)      # one peer report
    print(f"     after ONE remote report: tx {kf.tx('ch26'):+8.1f} +-{kf.tx_sd('ch26'):8.1f}"
          f"   path {kf.path('ch26'):+8.1f} +-{kf.path_sd('ch26'):8.1f}"
          f"   SUM {kf.bias('ch26'):+7.2f} +-{kf.bias_sd('ch26'):.2f}")
    print("     the SUM barely moves -- it was already known. The SPLIT is what arrives.")

    # -- 2. TRUST: grade a peer from the innovations of its own reports -----------------
    print("\n  2. TRUST -- a GNSS-equipped clock grades a peer by ITS OWN residuals")
    print(f"     {'peer':>10} {'true err sd':>12} {'claimed':>9} {'meas sd':>9} {'meas mean':>9}  verdict")
    for label, true_sd, bias_ns in (("good", 2.0, 0.0), ("noisy", 25.0, 0.0),
                                    ("skewed", 2.0, 40.0)):
        k2 = BBGKalman([Arm("extint", 2.19, bias=False), Arm("ch26", 1.0)])
        t2 = 0.0
        innov = []
        for i in range(900):
            k2.predict(1.0)
            k2.update("extint", t2 + rng.gauss(0, 2.19), accest_to_sigma(30.0))
            k2.update("ch26", t2 + TRUE_TX + TRUE_PATH + rng.gauss(0, 1.0))
            if i % 30 == 0:                       # a peer report every 30 s
                z = TRUE_TX + bias_ns + rng.gauss(0, true_sd)
                y, _ = k2.observe_tx("ch26", z, 2.0)   # CLAIMED sigma is 2.0 for all
                innov.append(y)
        # DISCARD THE BURN-IN. tx starts at a 1e8 ns^2 prior, so the FIRST reports have
        # innovations of hundreds of ns no matter how good the peer is -- they measure
        # our ignorance, not its error. Grading a peer on those makes every peer look
        # terrible, which is what the first version of this demo did.
        innov = innov[5:]
        meas = statistics.pstdev(innov)
        mean = statistics.mean(innov)
        sem = meas / math.sqrt(max(len(innov), 1))
        skew = abs(mean) > 3 * sem
        verdict = ("DISTRUST: skewed" if skew else
                   "DISTRUST: noisy" if meas > 3 * 2.0 else "trusted")
        print(f"     {label:>10} {true_sd:12.1f} {2.0:9.1f} {meas:9.1f} {mean:+9.1f}"
              f"  {verdict}")
    print("     NOTE THE FAILURE: the skewed peer reads as TRUSTED. A CONSTANT offset is")
    print("     absorbed into tx and leaves the residuals clean -- residuals can measure a")
    print("     peer's NOISE but never its BIAS. That is constant-offset-needs-known-truth")
    print("     one level up, and it is a property of the estimator, not of this code.")

    # TWO peers on the same transmitter DO expose a constant offset, by disagreeing.
    print("\n     with TWO peers on the same transmitter, the skew becomes visible:")
    k4 = BBGKalman([Arm("extint", 2.19, bias=False), Arm("ch26", 1.0)])
    t4 = 0.0
    dis = []
    for i in range(900):
        k4.predict(1.0)
        k4.update("extint", t4 + rng.gauss(0, 2.19), accest_to_sigma(30.0))
        k4.update("ch26", t4 + TRUE_TX + TRUE_PATH + rng.gauss(0, 1.0))
        if i % 30 == 0:
            a_rep = TRUE_TX + rng.gauss(0, 2.0)            # honest peer
            b_rep = TRUE_TX + 40.0 + rng.gauss(0, 2.0)     # skewed peer, same transmitter
            dis.append(b_rep - a_rep)
            k4.observe_tx("ch26", a_rep, 2.0)
    m, sd = statistics.mean(dis), statistics.pstdev(dis)
    sem = sd / math.sqrt(len(dis))
    print(f"     peerB - peerA over {len(dis)} reports: {m:+.1f} +- {sem:.1f} ns "
          f"({abs(m)/sem:.0f} sigma)  -> one of them is skewed by ~{abs(m):.0f} ns")
    print("     which of the two is wrong still needs a third peer, or a known path delay.")
    print("     a clock with NO GNSS cannot run ANY of this -- it has no truth to residual")
    print("     against, so trust must be inherited from clocks that do. That is a network")
    print("     problem with its own failure modes, not a filter problem.")

    # -- 3. DECAY -> CADENCE: revisit rate falls out of the transmitter's own stability --
    print("\n  3. DECAY -- how long a bias stays good is set by the SIGNAL, not by us")
    print(f"     {'arm':>12} {'tx_q sd':>9} {'holdover ns after idle:':>26}")
    print(f"     {'':>12} {'ns/sqrt(s)':>9} {'0':>8} {'10 min':>8} {'1 h':>8} {'6 h':>8}")
    for name, q in (("stable tx", 0.005), ("typical", 0.02), ("wandering", 0.20)):
        row = []
        for idle in (0, 600, 3600, 21600):
            k3 = BBGKalman([Arm("extint", 2.19, bias=False),
                            Arm("a", 1.0, tx_q_ns2_s=q**2)])
            for _ in range(600):
                k3.predict(1.0); k3.update("extint", 0.0, accest_to_sigma(30.0))
                k3.update("a", 0.0)
            P = [r[:] for r in k3.P]
            bidx = list(k3.tx_index.values()) + list(k3.path_index.values())
            qm = {k3.tx_index["a"]: q**2, k3.path_index["a"]: Q_PATH}
            for _ in range(int(idle)):
                P = _predict_cov(P, k3.n, 1.0, bidx, per_arm=qm)
                H = [0.0]*k3.n; H[0] = 1.0
                P = _cov_update(P, k3.n, H, accest_to_sigma(30.0)**2)
            row.append(holdover_phase_sd(k3, 300.0, P=P))
        print(f"     {name:>12} {q:9.3f} " + " ".join(f"{v:8.2f}" for v in row))
    print("     same receiver, same 1 ns arm -- only the TRANSMITTER differs.")
    print("     So revisit cadence is not a policy: it is what the signal's drift demands.")


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "demo":
        _demo()
    elif cmd == "network":
        _demo_network()
    elif cmd == "warmup":
        _warmup()
    else:
        print(__doc__.strip().split("\n")[0])
        print("usage: bbgkf.py demo | network | warmup")
