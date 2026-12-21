#!/usr/bin/env python3
"""wms -- the WATERMARK SOLUTION for one airspy_stream capture (layer B of the cold-start provenance; Caleb, 2026-12-18).
docs/design/bbgld-cold-start-from-hd-radio.md, "Interfaces", B.  Comb only plus the PPS: no host clock is read.

Per QUIET segment (role Q, the 30.048 MHz tune where the PPS is resolvable):
  proof   RULE 1 on EVERY capture: require_signals.comb_grid_db (carriers notched, MEDIAN fold) on the 64 kHz grid against
          its rivals, after an exact rational resample (6 MS/s / 32 kHz = 187.5 is not an integer: 16/15; the R2's 10 MS/s: 28/25), median over 0.4 s slices;
  rate    the receiver's rate against the PHC, from the harmonic-fit SLOPE across the 64 kHz lines (immune to a common
          displacement), with its sd;
  anchor  fine time: the comb's phase slope across its lines, folded on ONE GLOBAL 375-sample grid (fold_grid 375,
          grid_origin 0: a block's phase is relative to its FIRST sample, and 65,536 mod 375 = 286, the 12-18 defect),
          fitted per Q by a quadratic (the Mini's rate wanders ppb/s), and the Q-to-Q bridge is a cubic HERMITE matching
          phase AND rate at both edges (a straight line was wrong by up to 4 ns on calretune6);
  cell    the PPS: the segment's power folded at one PHC second with the comb's rate; the best slot, the next slot, the
          margin in dB, and the edge refined to a fraction of a sample; the comb edge nearest it is the whole second.  The
          PPS's OWN other edge is excused from the rivals where the host states its edges are exactly 0.5 s apart
          (PPS_EDGE_SEP_S; 2026-12-20), so a symmetric PPS is accepted on either edge and test 3 counts half seconds;
  second  which PHC second: the least-delayed PHC read bounds the edge's PHC time from above (loss- and rate-corrected); it
          is named whole or half second by that bound, and the edge must sit within SECOND_POS_MIN_S..SECOND_POS_MAX_S of it
          (the POSITION GUARD, 2026-12-20: a structure that wins every fold off the second is refused by where it is).
Samples: the sidecar's sample_type (INT16_IQ from the Airspy worker, U8_IQ from bbgld's one-stream RTL item); a missing or
unknown type is refused.  A counted loss is located only where the receiver's loss quantum is measured (RETUNE_QUANTA).  An
RTL one-stream capture in tuner mode loses RTL_RETUNE_SLIP samples at EVERY retune its record says the worker made: that is
COUNTED, not detected, and tests 3 and 4 then check it in the capture (RTL_SLIP_RATES; direct sampling is refused by name).
Per EXCURSION (role X): the comb family chosen by COHERENCE, never by power (at 207 MHz the strongest folded powers are
not the comb), its fine time against the Q bridge (comb-at-X), and the carry.
THE DROP VERDICT, four tests, each with its number and tolerance, PASS only if all pass:
  1, 2  the transport tests from airspy_stream (counts; count against PHC elapsed);
  3     PPS against comb: the PPS interval in samples against the comb rate's prediction;
  4     Q-X-Q closure: the last Q's anchors against the Hermite prediction from the two before, in ns.
    python3 wms.py --selftest [--quick]             # a physically simulated stream: comb edges truncated onto a 3.2 ns grid,
                                                    # a PPS, a wandering receiver rate, a drop that must be CAUGHT
    python3 wms.py CAPTURE.cs16 [--json OUT]        # the sidecar is CAPTURE.json beside it (or airspy_stream's meta path)
"""
import argparse, hashlib, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, "..", "..", "tools"))
sys.path.insert(0, HERE); sys.path.append(TOOLS)
VERSION = "2026-12-20-rate-fold"
# (2026-12-18-x-fine-time: fine time inside an excursion from that excursion's own comb)
# VERSION changes when the time an ACCEPTED mark receives could change: a change of method in the fine time, the cell integer, the rate
# or the band delay. It does NOT change for a speed-up that is bit-identical on the regression capture, nor for a change in which
# captures are accepted (a location or refusal rule). The arms hash it into core_version, and the desk starts a new segment on a
# change, so a bump means "the marks' time may have stepped" and nothing else (the lead + Survey + Caleb, 2026-12-18).
# 2026-12-20-pps-edge is a bump under that rule, at the lead's request: the SECOND's naming changed method (an anchor may now take the
# PPS's half-second edge, and the PHC bound is loss- and rate-corrected), so a capture the old code refused can now give marks a whole
# second it never could, and a reader of a mark must be able to tell which rule named it. Identical on the four kept Airspy captures.
F_COMB = 32000.0; LINE_HZ = 64000.0; CELL = 1 / LINE_HZ          # 15.625 us
RIVALS = (32000.0, 64000.0, 16000.0, 12800.0, 20000.0, 25000.0, 40000.0, 50000.0)
PROOF_MIN_DB = 8.0            # 64k on-minus-mid must clear this AND beat every CONTAINING rival by 3 dB (a grid whose lines land on
                              # every 64k point: 12.8k, 16k, or a multiple of 64k).  ⚠ 2026-12-19: the rule was "beat EVERY rival", and it
                              # refused six TimeHat captures whose comb read 30 dB because an INDEPENDENT 40 kHz raster (a real emitter
                              # at FoB0, 27 dB) was in the band: 64 is not a multiple of 40, so that grid cannot make the 64k column and
                              # cannot masquerade as the comb.  Non-containing rivals are RECORDED (independent_rasters), never refused.
                              # `2026-12-19-a-40khz-raster-at-fob0-and-the-proofs-rival-rule.md`
                              # ⚠ 2026-12-21 (Caleb, from Survey's MadHat BBG2 refusal at 06:12:25Z): JUDGED only where 64k/g is ODD (12.8k)
                              # or g is a multiple of 64k.  A grid with 64k/g EVEN (16k, 8k) has a point on the 64k MID column, so a raster
                              # on it fills the mid column and fails the 64k score on its own (the 12-19 page says so); what it adds is a
                              # score for the COMB'S OWN even family.  In the 16k fold the comb's odd and even lines and its empty half-orders
                              # share one column (a quarter, a quarter and half the rows), so the 16k median is an order statistic at the
                              # boundary of the rows the comb lights: band-edge rows and anything at the half-order column move it.  MEASURED
                              # at 30.048 MHz (evens 12.5 dB under the odds all night, 64k 11.4-11.8): 16k sat near its night median of 4.65 dB
                              # except for ~26 min, 06:07-06:33Z, when it rose to 7.1-10.1 dB (Survey's registered solves, 2026-12-20-rate-fold)
                              # with the line levels inside the other captures' range, to about 1 dB (Caleb's 0.87 s spectra; the 16k fold's
                              # half-order rows up ~8 dB, origin open).  Those solves refused 06:12:25Z on the proof, the night's one proof
                              # refusal in 74 captures, and the five around it cleared by 0.03-1.06 dB.  Where the comb carries its own
                              # half-orders (the period-2 edge modulation, measured on the dongles at UHF) the 16k score rises with the comb's
                              # SNR while the 64k score stays at the even/odd split, so the old rule refused a STRONGER comb [selftest case 5].
                              # Of the grids with 64k/g odd only 12.8k is in RIVALS: 64k/3 (21.33k) and 64k/7 (9.14k) are never scored, and
                              # none of the channel rasters we know (10, 12.5, 25, 200 kHz) is a containing grid (Survey, review of a32b7b5).
PROOF_MIN_DB_X = 4.0          # at an EXCURSION tune the comb is weaker by design (12 dB down at 207 MHz on the Mini, calretune6) so the
                              # floor is lower; the structured spread (64k over every rival by 3 dB) is still required and is the tell
SETTLE_S = 0.25               # discarded at the start of every segment before any statistic
BLOCK = 120000                # fold block, samples (20 ms at 6 MS/s; a whole number of 375)
COH_MIN = 0.9                 # a family below this coherence is not the comb
ANCHOR_RMS_MAX_NS = 50.0      # a Q anchor whose quadratic fit leaves more than this rms is BROKEN (a drop or a step inside it) and
                              # is refused BY NAME.  MEASURED 2026-12-18, TimeHat Mini 6 MS/s, 5 s anchors: healthy 0.65 and 4.7 ns;
                              # the anchor holding a 1,441,792-sample reported drop read 507 ns and a rate 1,074 ppb off, and every
                              # downstream verdict (comb-at-X at 207, closure, block location) failed without naming it.
SECOND_MARGIN_S = 0.25        # the edge's PHC bound must be this close to a whole/half second
SECOND_POS_MIN_S = -0.001     # ... and, the POSITION GUARD (2026-12-20), the chosen edge must sit between these of that whole/half second by
SECOND_POS_MAX_S = 0.005      # the PHC reads (loss- and rate-corrected bound): an upper bound, so the edge's position is the least-delayed
                              # read's latency, MEASURED +0.2 to +2.1 ms on 423 Airspy anchors (TimeHat, MadHat, 12-18/19; the negative
                              # values in those records, to -2.35 ms, were located retune losses the old bound ignored).  SECOND_MARGIN_S
                              # alone accepted any edge within 0.25 s: a structure 31.5 ms past the half second (TimeHat's i226, 5.4 dB
                              # under the PPS on 12-18 16:20Z) is 2,016 cells exactly, so if it ever won every anchor's fold the cell
                              # would be right, test 3 would pass and every mark would be 31.5 ms off.  The guard judges POSITION, not cell.
                              # ⚠ The +5 ms is MEASURED on the Airspy only; the RTL's least-delayed read latency (32,768-sample libusb
                              # transfers) is not, so the first one-stream RTL capture's position_ms is that measurement: if it sits above
                              # +5 ms, measure it per receiver, never widen the bound to pass it.  RESIDUAL (the lead, 12-20): a structure
                              # inside the 6 ms window AFTER the true edge and 3 dB stronger in every anchor's fold still gives marks off by
                              # its delay; the margin is the only defence there.
PPS_EDGE_SEP_S = {"TimeHat": 0.5, "MadHat": 0.5, "NewHat": 0.5}
                              # per HOST (the sidecar's "host"): the PPS's two edges sit EXACTLY this far apart, so either is a whole or a
                              # half second and either gives the same cell (0.5 s = 32,000 cells).  i210 (MadHat, NewHat): PEROUT 1 Hz at the
                              # forced 50 % duty, 62,500,000 ticks of 8 ns per half.  TimeHat's i226: rising at +500 ms exactly, falling on
                              # the second (the lead, 2026-12-20).  With it stated, the PPS's OWN other edge is excused from the margin's
                              # rivals and test 3 counts half seconds; an unlisted host keeps the partner as a rival (a symmetric PPS is then
                              # refused, as before).  MEASURED 2026-12-20: NewHat's L leg (BBG0, PPS unpadded, DC) folds its two edges to
                              # 27.3 and 27.15 dB, so the old rule read a margin of 0.13 dB on a PPS 15 dB over a comb edge.
PPS_PARTNER_TOL_S = 6e-6      # the partner window about best +/- the separation (3 bins of 2 us; the two edges are exact on the PHC's tick)
PPS_SCORE_BINS = 2            # pps_cell scores each slot as the sum of this many adjacent 2 us fold bins, and seeds refine_edge at the
                              # span's middle with a reach covering it (2026-12-20).  With one bin, a PPS edge straddling a bin boundary
                              # lost up to 2.9 dB (sim, 2.4 MS/s) while its rival, the best-placed of the comb edges, kept its best bin:
                              # MEASURED on MadHat's R2 (Q0 12-18 22:00Z, 10 MS/s) the slot moved 2.2 dB with the fold's start and the
                              # rival 0.5.  And the seed (the best bin's START) was often more than a bin from the edge, out of refine_edge's
                              # +/-10 samples: on that Q0 the old refined edge sat 28 samples (2.8 us) BEFORE the true one (41 dB over the
                              # floor there, noise at the old position), and on the four kept captures 10 to 37 samples off, so test 3 read
                              # -21 to +8 samples on clean captures (now -3.7 to +0.3).  The cell survived (n_edge needs only +/-7.8 us), the
                              # counting did not always: one capture's -8,202.6 is now the quantum, -8,192.0.  Acceptance only: no time moves.
SAMPLE_TYPES = {"INT16_IQ": (np.int16, 0.0, 1.0),               # libairspy int16, used raw (every threshold here is a ratio)
                "U8_IQ": (np.uint8, 127.5, 1.0 / 127.5)}        # librtlsdr u8, (v - 127.5) / 127.5 (bbgld_radio's one-stream RTL record)
FINE_FR_MAX = 0.4             # fine_series sums comb lines only to |f| <= this x fs (2026-12-20): at 2.048 MS/s (one period per 64-sample
                              # grid) kmax 96 reached +-3.07 MHz, past Nyquist, so aliased lines carried wrong labels: a one-sample (488 ns)
                              # sawtooth and an anchor rms of 106-126 ns on NESDR1, against 1.45 ns capped.  At 6 and 10 MS/s the cap is
                              # 150 and 250, above kmax: the Airspy's K, and every Airspy record, are unchanged
CLOSURE_TOL_NS = 50.0         # test 4, when a mark inside the gap RIDES the bridge (no comb fine time at that X)
CLOSURE_INT_TOL_NS = 3906.25  # test 4 when every X in the gap has its own comb fine time: the bridge then carries only the cell
                              # INTEGER, and a quarter cell is the integer check
X_FIT_RMS_MAX_NS = 50.0       # the in-X fine-time fit (comb minus bridge, smoothed) must leave less than this, else the bridge stays
X_PREPASS_S = 1.0             # the excursion's candidate families are scored on their FIRST and LAST second (coherence, D, sd, and the
                              # DRIFT of D between the two); only the picked family gets the full per-block series. Profiled 12-18
                              # (16:20Z, gt): six full series per excursion were 76 of a 120 s solve. The pick and its fine time are
                              # unchanged by construction. The last second is required: a family at +8,774 Hz on 105.5 MHz read sd 36 ns
                              # over the first second and 464 ns over the excursion (its D drifts by hundreds of ns: not locked to our
                              # comb), and a first-second-only pre-pass made it a usable candidate and refused the excursion as ambiguous
X_FAMILY_TIE_COH = 0.02       # families whose coherence is within this of the best are TIED; the tie goes to the smaller |off_hz| (nearest the
                              # fundamental), and the record says which rule picked.  A sideband family (f_m multiples: 12 kHz on the i226 at
                              # adj 0, 8 kHz on an i210) is as coherent as the line and MEASURED to agree with it in D to under 1 ns (16:35Z Mini,
                              # both tunes), so the pick does not move the time; the ambiguity gate below is for the case where it would
X_FIT_CLIP_MAX = 0.05         # and may clip no more than this fraction of its blocks: a STEP inside the excursion (a sample slip) puts the
                              # minority side outside 4 MAD and the clipped fit then reads clean on the survivors (found by the selftest's
                              # 6-sample slip, 12-18); a Gaussian series clips well under 1 %
X_BRIDGE_AGREE_S = CELL / 4   # and the comb at X must agree with the bridge to a quarter cell before it replaces it (Survey's
                              # condition, 12-18: half a cell is the limit of the wrap; a quarter is the margin)
PPS_EDGE_TOL_CELL = 0.25      # test 3's tolerance in cells: it decides the CELL integer across the bracket, and the PPS edge's own
                              # scatter is samples (0.03-0.07 on the Mini at 6 dB margin, 3.2 at 4.6 dB, 21.8 on the R2 at 10 MS/s);
                              # finer slips are test 4's and comb-at-X's to catch (50 ns)
BAND_DELAY = {"airspy-2E9C7DD7": {207.0e6: {"ns": -3.9, "sd_ns": 2.0, "cal_id": "mini207-1218", "gains": {"lna": 11, "mixer": 8, "vga": 5},
                                            "basis": "2026-12-18-timehat-mini-band-delay-and-i226-tick.md, one session"}}}
# a band-delay cal is a value AT A CONFIGURATION: it applies only to a segment at the cal's gains (the lead, 12-18: today's
# records at 14/8/5 read -14 and -26 ns at 207 against the morning's -3.9 at 11/8/5), else the mark carries assumed0's bound


def cal_applies(bd, gains):
    """True when the segment's gains equal the cal's on every key the cal names (a cal without gains applies to nothing)."""
    cg = (bd or {}).get("gains") or {}
    return bool(cg) and all((gains or {}).get(k) == v for k, v in cg.items())


# ------------------------------------------------------------------------------------------------------ primitives
def fold_grid(fs):
    """The global fold grid: the smallest whole number of samples holding a whole number of comb periods."""
    from fractions import Fraction
    r = Fraction(fs).limit_denominator(10 ** 6) / Fraction(F_COMB)      # samples per period
    return r.numerator * (1 if r.denominator == 1 else 1), r.denominator   # (grid samples, periods per grid)


def exact_ratio(fs, pmax=32):
    """The rational p/q nearest 1 (p, q <= pmax; downsampling penalised, since it discards band edges) that makes fs*p/q a
    whole multiple of the 64 kHz LINE spacing (which the 32 kHz grid then divides too), so comb_grid_db can fold both:
    6 MS/s -> 16/15 (6.4), 10 MS/s -> 28/25 (11.2), 2.5 MS/s -> 32/25 (3.2); a multiple already -> 1/1.  ⚠ First built on
    the 32 kHz grid: at 10 MS/s that chose 6/5 = 12 MS/s, where 64 kHz does not divide, and the 64k rival silently
    vanished from the proof (MadHat R2, 2026-12-18)."""
    from fractions import Fraction
    r = Fraction(fs).limit_denominator(10 ** 6) / Fraction(LINE_HZ); best = None
    for q in range(1, pmax + 1):
        for p in range(1, pmax + 1):
            if (r * p / q).denominator == 1:
                k = (abs(np.log(p / q)) + (0.1 if p < q else 0.0), p)
                if best is None or k < best[0]: best = (k, p, q)
    if best is None: raise ValueError(f"rate {fs}: no exact fold with p, q <= {pmax}")
    return best[1], best[2]


def resample_rational(x, p, q):
    """Exact p/q resampling of complex baseband by FFT (zero-pad up, or keep the central band down): a CW line keeps its
    frequency exactly.  resample_16_15 of comb_rival.py, generalised."""
    if p == q: return x
    n = (x.size // q) * q; x = x[:n]; m = n * p // q
    X = np.fft.fft(x.astype(np.complex128)); Y = np.zeros(m, np.complex128); k = min(n, m); h = k // 2
    Y[:h] = X[:h]; Y[m - (k - h):] = X[n - (k - h):]
    return (np.fft.ifft(Y) * (m / n)).astype(np.complex64)


EPS_MAX = 20e-6               # the receiver-vs-PHC rate the proof's slices are sized for when no rate is measured (a cold PHC at
                              # adj 0 against a dongle crystal; the Mini reads 3.5 ppm).  Since 2026-12-20 the proof is sized for
                              # max(EPS_MAX, |measured eps|): TimeHat's PHC, slewed by bbgld to -55.7 ppm, put the comb 52 ppm from
                              # the Mini, and at -152 ppm (simulated) the EPS_MAX slices smeared the 64k column to 3.7 dB
PROOF_SLICE_MIN_S = 0.001     # the shortest proof slice (was 0.005): at 160 ppm and 11.2 MS/s the slice must be 1.1 ms
EPS_FOLD_MAX = 390e-6         # the largest |eps| the fold unwraps across 20 ms blocks (|eps| x BLOCK/fs < CELL/2): the proof is never
                              # sized beyond it (the lead, review of ed3cb10)
RATE_SD_SIZE_PPM = 0.1        # comb_rate sizes the proof only when its sd is under this: MEASURED 2.5 ppb median, 3.0 max over 312 TimeHat
                              # anchors, so 40x margin; an absent comb can still fit 8 'lines' from carriers (12 dB in a +-3 kHz window is
                              # ~1.6 dB over that window's noise maximum), and its rate then must not size anything (the lead)


MEM_MAX_MB = 300              # peak RSS of one solve() on a 10 MS/s production capture, asserted in the selftest (2c)
PROOF_MAX_S = 1.0             # the proof reads at most this much of a segment: enough slices for a robust median, bounded memory


def comb_proof(src, a, b, fs, slice_s=None, max_s=PROOF_MAX_S, min_db=PROOF_MIN_DB, eps=0.0):
    """RULE 1: the hive's detector on the 64k grid and its rivals; -> {grid: median dB}, verdict.
    SHORT SLICES (comb_rival.py's rule, re-learned here on the 10 MS/s simulation): the lines sit at n x 64 kHz x (1 + eps),
    so across the band they are spread by eps x fs/2, and a slice whose bins are finer than that smears the fold's on-grid
    column (0.4 s slices: 17 dB at 6.4 MS/s, 4 dB at 11.2 MS/s for the SAME comb).  The slice is sized so that spread is
    under one bin at max(EPS_MAX, |eps|) (eps: the MEASURED receiver-vs-PHC rate, comb_rate's r - 1; 2026-12-20), the median
    over slices is reported, and the slice length is recorded.  The detector itself (require_signals.comb_grid_db) is untouched:
    a shorter slice costs per-slice SNR (about 10 log10 of the length ratio), never the fold's exactness.
    STREAMED: each slice is read from src(i, j) and resampled on its own, so the working set is one slice (MadHat ran out of
    memory on 2026-12-18 when whole 10 MS/s segments were materialised)."""
    import require_signals as RS
    pq, qq = exact_ratio(fs); fs_r = fs * pq / qq
    eps_sized = max(EPS_MAX, min(abs(float(eps)), EPS_FOLD_MAX))
    if slice_s is None: slice_s = max(PROOF_SLICE_MIN_S, min(0.4, 2.0 / (eps_sized * fs_r)))
    L = int(fs_r * slice_s); Lr = -(-L * qq // pq) if (pq, qq) != (1, 1) else L; Lr = -(-Lr // qq) * qq
    b = min(b, a + int(max_s * fs)); ns = max(1, (b - a) // Lr); vals = {int(g): [] for g in RIVALS if abs(fs_r / g - round(fs_r / g)) <= 1e-9}
    for i in range(ns):
        x = src(a + i * Lr, a + (i + 1) * Lr)
        if (pq, qq) != (1, 1): x = resample_rational(x, pq, qq)
        for g in vals: vals[g].append(RS.comb_grid_db(x[:L], fs_r, g))
    out = {g: float(np.median(v)) for g, v in vals.items()}
    d64 = out.get(64000, -99.0)
    judged = {g: v for g, v in out.items() if g not in (64000, 32000) and ((64000 % g == 0 and (64000 // g) % 2 == 1) or g % 64000 == 0)}
    # ^ grids that put a point on every 64k ON point and none on its MID points (64k/g odd), or multiples of 64k: only these can
    #   fill the on column with the mid column empty, i.e. masquerade.  64k/g even (16k) also fills the mid column; it is recorded.
    indep = [{"grid_hz": g, "db": round(v, 2)} for g, v in out.items() if g not in (64000, 32000) and g not in judged and v >= min_db]
    ok = d64 >= min_db and all(d64 > v + 3.0 for v in judged.values())
    return {"present": bool(ok), "db": out, "min_db": min_db, "slices": ns, "slice_s": slice_s, "read_s": (b - a) / fs, "eps_sized": eps_sized,
            "judged_rivals": sorted(judged), "independent_rasters": indep}


RATE_MAX_N = 1 << 21          # samples the rate fit transforms (2.1 M: 4.8 Hz bins at 10 MS/s; a complex64 FFT of n costs about 40 n bytes
                              # of peak RSS in numpy 2.4, so 2^22 peaked at 330 MB and 2^21 at about 170; sd_ppm 0.001 to 0.002, ample)


def comb_rate(src, a, b, fs, min_snr_db=12.0):
    """Receiver rate against the PHC from the harmonic-fit SLOPE over the 64 kHz lines (Survey's seqpps.comb_rate, on an
    array).  -> r = observed spacing / 64 kHz; samples per PHC second = fs / r.  Reads src(a, a + n), n a power of two."""
    n = min(RATE_MAX_N, 1 << int(np.floor(np.log2(b - a)))); x = src(a, a + n); k_ = np.arange(n, dtype=np.float32); x *= (0.5 - 0.5 * np.cos((2 * np.pi / (n - 1)) * k_)).astype(np.float32); del k_
    Z = np.fft.fft(x); del x                                                  # complex64 in, complex64 out (numpy >= 2)
    X = Z.real.astype(np.float32); X *= X; Y = Z.imag.astype(np.float32); Y *= Y; X += Y; del Y, Z; X = np.fft.fftshift(X)
    df = fs / n; f = (np.arange(n) - n // 2) * df; M = int(0.45 * fs // LINE_HZ); W = max(2, int(3000 / df)); rows = []
    c_est, best = 0.0, -1.0
    for m in (-1, 0, 1):
        k = int(round(m * LINE_HZ / df)) + n // 2; j = k - W + int(np.argmax(X[k - W:k + W]))
        if X[j] > best: best, c_est = X[j], f[j] - m * LINE_HZ
    for m in range(-M, M + 1):
        k = int(round((m * LINE_HZ + c_est) / df)) + n // 2; lo, hi = k - W, k + W
        if lo < 2 or hi > n - 2: continue
        w = X[lo:hi]; j = int(np.argmax(w)); med = np.median(w); snr = 10 * np.log10(w[j] / med) if med > 0 else 0.0
        if snr < min_snr_db or j < 1 or j > w.size - 2: continue
        y0, y1, y2 = np.log(w[j - 1]), np.log(w[j]), np.log(w[j + 1]); den = y0 - 2 * y1 + y2
        rows.append((m, f[lo + j] + (0.5 * (y0 - y2) / den if den else 0.0) * df, snr))
    if len(rows) < 8: return {"ok": False, "why": f"{len(rows)} lines over {min_snr_db} dB", "n_lines": len(rows)}
    R = np.array(rows); keep = np.ones(len(R), bool)
    for _ in range(5):
        co = np.polyfit(R[keep, 0], R[keep, 1], 1); res = R[:, 1] - np.polyval(co, R[:, 0])
        s = np.median(np.abs(res[keep] - np.median(res[keep]))) * 1.4826 + 1e-9; nk = np.abs(res) < 4 * s
        if nk.sum() < 8 or (nk == keep).all(): break
        keep = nk
    co, cov = np.polyfit(R[keep, 0], R[keep, 1], 1, cov=True); r = abs(co[0]) / LINE_HZ
    return {"ok": True, "r": float(r), "r_ppm": float((r - 1) * 1e6), "sd_ppm": float(np.sqrt(cov[0, 0]) / LINE_HZ * 1e6),
            "n_lines": int(keep.sum()), "intercept_hz": float(co[1]), "resid_hz": float(np.std(R[keep, 1] - np.polyval(co, R[keep, 0]))), "n_fft": n}


def folded_families(src, a, b, fs, top=6, sep_hz=1500.0, bw=1.5e6, r=1.0):
    """The strongest line families by folded power: [(offset_hz in [-32k, 32k), dB over the folded median)].  One FFT window
    (G x 4096 samples) in memory at a time.
    RATE-AWARE (2026-12-20): the lines sit at c + m x 64 kHz x r, r the measured receiver-vs-PHC rate (comb_rate), so the
    spectrum is folded at f / r, where they sit at c / r + m x 64 kHz exactly; the offset returned is c (the receiver's frame).
    Folding at f (r = 1) spread a family by +-bw x (r - 1): +-78 Hz, 10 bins, at 52 ppm (TimeHat, 2026-12-20)."""
    G, _ = fold_grid(fs); NF = G * 2048; nb = int(round(NF * LINE_HZ / fs))             # bins per 64 kHz (7.8 Hz at 10 MS/s; was 4096)
    fr = np.fft.fftfreq(NF, 1 / fs); m = np.abs(fr) < bw; idx = np.round(fr[m] / float(r) / (fs / NF)).astype(int) % nb
    P = np.zeros(nb); k_ = np.arange(NF, dtype=np.float32); w = (0.5 - 0.5 * np.cos((2 * np.pi / (NF - 1)) * k_)).astype(np.float32); del k_; n = 0
    for i in range((b - a) // NF):
        x = src(a + i * NF, a + (i + 1) * NF); x *= w; Z = np.fft.fft(x); del x
        X = Z.real.astype(np.float32); X *= X; Y = Z.imag.astype(np.float32); Y *= Y; X += Y; del Y, Z
        P += np.bincount(idx, X[m], nb); n += 1
    P /= max(n, 1); L = 10 * np.log10(P / np.median(P)); df = fs / NF; out = []; Lm = L.copy()
    for _ in range(top):
        j = int(np.argmax(Lm)); a_, b_, c_ = np.log(P[j - 1]), np.log(P[j]), np.log(P[(j + 1) % nb])
        off = (j + 0.5 * (a_ - c_) / (a_ - 2 * b_ + c_)) * df; out.append((float(((off + F_COMB) % LINE_HZ - F_COMB) * r), float(L[j])))
        k = int(sep_hz / df); Lm[np.arange(j - k, j + k + 1) % nb] = -99
    return out


def fine_series(src, a, b, o, fs, f0, blk=BLOCK, kmax=96, fr_max=FINE_FR_MAX, r=1.0):
    """Per block: (centre TRUE sample, fine time mod CELL, coherence, amplitude).  src(i, j) reads RECORDED samples i..j;
    o = true index - recorded index (samples lost before this segment).  Blocks start on the GLOBAL grid of the true index;
    one block is in memory at a time.
    RATE-AWARE (Survey's finding, 2026-12-20): a line at fr (PHC frame) sits at fr x r in the receiver's, r the MEASURED rate
    (comb_rate).  Each line is evaluated as sum_n y(n) exp(-2 pi i fr r (n - n0) / fs): with n - n0 = m G + j that is
    sum_m exp(-2 pi i K m eps) FFT_G(y_m)[K] times exp(-2 pi i K eps j / G), K = fr G / fs, eps = r - 1, and the last factor is
    taken at the sub-block's centre (j = (G - 1) / 2): exact in phase to first order, an amplitude loss of (pi K eps)^2 / 6
    (0.04 % at K = 96, 160 ppm); the phases are referenced to the block's centre, where its fine time is labelled.  r = 1 is
    the old fold exactly.  Until then every block was folded at the NOMINAL period, which
    smears line fr by 2 pi fr eps x the block: TimeHat's fine-time coherence fell to 0.72 at 52 ppm and wms refused every
    capture after bbgld's runaway slew.  The fine time keeps its meaning: the edge relative to n0 on the nominal global grid,
    walking at eps across blocks (q_fit's rate term), so blocks unwrap only while |eps| x blk < CELL / 2 (390 ppm at 20 ms).
    FRAME (the lead's question, 12-20): the fine time is in RECEIVER (sample-count) seconds on the nominal grid, Phi(t) = r c - eps t
    for edges at sample-count times j CELL / r + c, which is what t_of consumes (T - T_edge = dt - dPhi = r dt).  MEASURED on pure
    lines (no noise, known r and c): within -0.90..+0.85 ns of it at -160 ppm, -0.33..+0.37 at -55.7, -0.04..+0.01 at -3.5, against
    up to +15.4 ns from r x Phi.  That residual is periodic in Phi with the cell (corr -0.94 with sin(2 pi Phi / CELL)) and scales
    with eps: the sub-block FFT's leakage between adjacent lines (a line at K(1 + eps) is off-bin by K eps).  The EXACT kernel at
    fr x r leaves under 0.08 ns at all three, so a leakage-matrix correction would remove it; not done (0.025 ns at the Mini's
    3.5 ppm, and it averages over a cell's walk), recorded with its bound."""
    G, per = fold_grid(fs); s0 = a + o; a_ = (-s0) % G; a += a_; s0 += a_; blk = (blk // G) * G
    if fr_max: kmax = min(kmax, int(fr_max * fs * 2 * per / LINE_HZ))  # in band only (FINE_FR_MAX): no alias carries a wrong label
    K = np.array([k for k in range(-kmax, kmax + 1) if k % (2 * per) == 0]); fr = K / (2 * per) * LINE_HZ; out = []
    g = np.arange(-CELL / 2, CELL / 2, 5e-9); E = np.exp(2j * np.pi * np.outer(g, fr))
    eps = float(r) - 1.0
    if eps:
        # phases referenced to the block's CENTRE (n0 + blk/2, where the block's fine time is labelled; K is even, so the whole-
        # period part of that shift is 1): referenced to n0 the series read eps x blk/2 early (-33 ns at -3.5 ppm, simulated)
        Mb = blk // G; mm = np.arange(Mb) + (G - 1) / (2.0 * G) - Mb / 2.0
        ROT = np.exp(-2j * np.pi * np.outer(mm, K * eps)).astype(np.complex64)
    for i in range((b - a) // blk):
        x = src(a + i * blk, a + (i + 1) * blk); n0 = s0 + i * blk
        y = x * np.exp(-2j * np.pi * f0 * (n0 + np.arange(blk)) / fs).astype(np.complex64)
        if eps:
            z = (np.fft.fft(y.reshape(-1, G), axis=1)[:, K % G] * ROT).mean(0)
        else:
            W = y.reshape(-1, G).mean(0); z = np.fft.fft(W)[K % G]
        am = np.abs(z); w = np.minimum(am, 3 * np.median(am)); u = w * z / am.clip(1e-30)
        S = np.abs(E @ u); g0 = g[np.argmax(S)]
        f = np.arange(g0 - 6e-9, g0 + 6e-9, 0.05e-9); S2 = np.abs(np.exp(2j * np.pi * np.outer(f, fr)) @ u); t = f[np.argmax(S2)]
        out.append((n0 + blk / 2, float(t), float(S2.max() / w.sum()), float(np.abs(np.sum(z * np.exp(2j * np.pi * t * fr))) / z.size)))
    return np.array(out)


def unwrap_cell(t): return np.unwrap(np.asarray(t) * 2 * np.pi / CELL) * CELL / (2 * np.pi)


def q_fit(series, fs):
    """Quadratic fit of a Q segment's fine time (unwrapped) in seconds of sample count: -> dict with poly and rms."""
    t = series[:, 0] / fs; u = unwrap_cell(series[:, 1]); p = np.polyfit(t - t.mean(), u, 2)
    return {"t_mid": float(t.mean()), "p": p.tolist(), "rms_ns": float(np.std(u - np.polyval(p, t - t.mean())) * 1e9),
            "t0": float(t[0]), "t1": float(t[-1]), "n": int(len(t)), "coh": float(np.median(series[:, 2]))}


def q_eval(q, t):
    p = np.poly1d(q["p"]); return float(p(t - q["t_mid"])), float(p.deriv()(t - q["t_mid"]))


def hermite(qa, qb):
    """Phase across the gap from qa's end to qb's start, matching phase AND rate at both edges; qb moved by whole cells
    onto qa's extrapolation.  -> (f(t), cells moved)."""
    ta, tb = qa["t1"], qb["t0"]; pa, ra = q_eval(qa, ta); pb, rb = q_eval(qb, tb)
    k = np.round((pb - (pa + ra * (tb - ta))) / CELL); pb -= CELL * k; h = tb - ta
    def f(t):
        s = (t - ta) / h
        return (2*s**3 - 3*s**2 + 1) * pa + (s**3 - 2*s**2 + s) * h * ra + (-2*s**3 + 3*s**2) * pb + (s**3 - s**2) * h * rb
    return f, int(k)


def pps_cell(src, a, b, o, fs, r, bin_s=2e-6, ncand=4, chunk=1 << 22, edge_sep_s=None, span=None):
    """Fold the segment's power at one PHC second (fs / r samples); -> the best slot and its rivals, the edge refined.
    Power is decimated chunk by chunk; sample labels are TRUE indices (recorded + o).
    RIVALS (2026-12-20): every candidate but the best, and the strongest bin outside the candidates' windows.  With edge_sep_s
    stated (PPS_EDGE_SEP_S, per host) the PPS's OWN other edge, the strongest bin within PPS_PARTNER_TOL_S of best +/- edge_sep_s,
    is EXCUSED and recorded (partner_db); without it the partner stays a rival.  Until 2026-12-20 the rivals were only the
    candidates near a whole number of half seconds from the best (the partner among them) plus that bin, so a symmetric PPS read
    a margin of 0 and a structure between the half seconds was never judged."""
    span = PPS_SCORE_BINS if span is None else span
    dec = max(1, int(round(fs * bin_s))); reach = refine_reach(span, dec, fs); per = fs / r / dec; s0 = a + o
    n = ((b - a) // dec) * dec; chunk = (chunk // dec) * dec; parts = []
    for i in range(0, n, chunk):
        x = src(a + i, a + min(i + chunk, n)); parts.append((np.abs(x) ** 2).reshape(-1, dec).mean(1))
    e = np.concatenate(parts); del parts; nb = int(per)
    ph = np.minimum((np.arange(e.size) % per).astype(np.int64), nb - 1)
    prof = np.bincount(ph, weights=e, minlength=nb)[:nb] / np.maximum(np.bincount(ph, minlength=nb)[:nb], 1)
    if span > 1: prof = sum(np.roll(prof, -k) for k in range(span))     # slot i scores bins i..i+span-1 (PPS_SCORE_BINS)
    md = np.median(prof); p2 = prof.copy(); cands = []; ib = []
    seed_at = 0.0 if span == 1 else span / 2.0                           # span 1: the bin's start, as before 2026-12-20
    for _ in range(ncand):
        i = int(np.argmax(p2)); p2[[(i + k) % nb for k in range(-20, 21)]] = md; ib.append(i)
        cands.append({"sample": float(s0 + (i + seed_at) * dec), "db": float(10 * np.log10(prof[i] / md))})
    best = cands[0]; partner = None
    if edge_sep_s:
        tolb = max(1, int(np.ceil(PPS_PARTNER_TOL_S * fs / dec)))
        for sgn in ((1,) if edge_sep_s == 0.5 else (1, -1)):
            c = int(round(ib[0] + sgn * edge_sep_s * per)) % nb; win = [(c + k) % nb for k in range(-tolb, tolb + 1)]
            j = win[int(np.argmax(prof[win]))]
            if partner is None or prof[j] > prof[partner]: partner = j
        p2[[(partner + k) % nb for k in range(-20, 21)]] = md            # the partner is not the strongest-other-bin rival either
    near_p = lambda i: partner is not None and min((i - partner) % nb, (partner - i) % nb) <= 20
    rivals = [c["db"] for c, i in zip(cands[1:], ib[1:]) if not near_p(i)] + [float(10 * np.log10(p2.max() / md))]
    rival = max(rivals)
    n0 = refine_edge(src, a, b, o, best["sample"], fs / r, reach=reach)
    out = {"edge_sample": n0, "db": best["db"], "next_db": rival, "margin_db": best["db"] - rival, "candidates": cands, "bin_s": dec / fs,
           "score_bins": span, "refine_reach": reach, "edge_sep_s": edge_sep_s}
    if partner is not None:
        out["partner"] = {"db": (float(10 * np.log10(prof[partner] / md)) if prof[partner] > 0 else None),   # None: no sample folded there
                          "offset_s": float(((partner - ib[0]) % nb) * dec / fs * r), "excused": True}
    return out


def refine_reach(span, dec, fs):
    """refine_edge's search half-width (samples) for pps_cell: the edge lies within span*dec/2 of the seed, plus one bin of smear (the
    fold's per-second bin index floors a non-integer bins-per-second, so one PPS moves by a bin); span 1 keeps the old 10.  RAISES
    (never clamps: a clamp would quietly cut the reach below where the edge can be) when the reach is HALF a comb-edge spacing
    (0.5 CELL fs) or more, where the search could land on the NEIGHBOURING comb edge: n_edge would then pick the wrong edge, every
    mark would move a whole cell, and test 3 could still pass because both anchors move together (the lead, 2026-12-20).  It holds
    with about 30 % to spare at 10, 6, 2.4 and 2.048 MS/s (43/78, 27/47, 13/18.75, 11/16); the old fixed 10 broke it below ~1.3 MS/s."""
    reach = 10 if span == 1 else max(10, (span // 2 + 1) * dec + 3)
    half = 0.5 * CELL * fs
    if reach >= half:
        raise ValueError(f"pps_cell: refine reach {reach} samples >= half a comb-edge spacing ({half:.2f} samples at {fs / 1e6:g} MS/s): "
                         f"the edge search could take the neighbouring comb edge and move every mark a cell")
    return reach


def refine_edge(src, a, b, o, n0, per, W=32, U=16, reach=10):
    """Sub-sample edge: average the upsampled POWER around every occurrence at period per (Survey's refine_edge).  n0 and the
    result are TRUE indices; the 2W-sample windows are read from src at recorded index true - o.  The peak is sought within
    +/- reach samples of n0 (10 until 2026-12-20, when a 20-sample fold bin at 10 MS/s put the seed out of reach: pps_cell)."""
    W = max(W, reach + 8); acc = np.zeros(2 * W * U); cnt = 0; s0 = a + o; j = int(np.ceil((s0 + W - n0) / per))
    while True:
        p = n0 + j * per; c = int(np.floor(p)); fr = p - c
        if c + W >= b + o: break
        if c - W >= s0:
            Z = np.fft.fft(src(c - W - o, c + W - o)); Zu = np.zeros(2 * W * U, complex); Zu[:W] = Z[:W]; Zu[-W:] = Z[-W:]
            acc += np.roll(np.abs(np.fft.ifft(Zu)) ** 2, -int(round(fr * U))); cnt += 1
        j += 1
    if cnt == 0: return float(n0)
    lo, hi = (W - reach) * U, (W + reach) * U; i = lo + int(np.argmax(acc[lo:hi])); y0, y1, y2 = acc[i - 1], acc[i], acc[i + 1]
    den = y0 - 2 * y1 + y2; d = (i + (0.5 * (y0 - y2) / den if den else 0.0)) / U - W
    return float(n0 + d)


def read_bound(side):
    """From the per-transfer PHC reads: t_upper(n) (ns, float) = the tightest upper bound on sample n's PHC time, and the
    delivery latency's spread about it.  Latency only ADDS, so the least-delayed read is the bound."""
    T = side["transfers"]; n = np.asarray(T["count_after"], np.float64); t = np.asarray(T["phc_ns"], np.float64); fs = side["rate_hz"]
    lat = t - n / fs * 1e9; i = int(np.argmin(lat)); t0, n0 = t[i], n[i]
    def f(s): return t0 + (s - n0) / fs * 1e9
    f.t0_ns, f.n0 = float(t0), int(n0)         # the least-delayed read, for the position guard's loss- and rate-corrected bound
    return f, {"rel_min_ms": 0.0, "rel_median_ms": float(np.median(lat - lat[i]) / 1e6),
               "rel_max_ms": float((lat - lat[i]).max() / 1e6), "n_reads": int(n.size)}


# ---------------------------------------------------------------------------------------------------------- solve
def sample_format(side):
    """The sidecar's sample_type -> (dtype, offset, scale).  REFUSES a missing or unknown type rather than guess: an int16 stream
    read as u8 (or the reverse) folds noise into a plausible comb (2026-12-20, the contract with the lead's one-stream RTL record)."""
    st = (side or {}).get("sample_type")
    if st not in SAMPLE_TYPES:
        raise ValueError(f"sample_type {st!r} in the sidecar: wms reads only {sorted(SAMPLE_TYPES)}, and does not guess")
    return SAMPLE_TYPES[st]


def load_capture(path, side_path=None):
    """The capture (one stream file: .cs16 from the Airspy worker, .iq u8 from a one-stream RTL item) and its sidecar; the
    memmap's dtype is the sidecar's sample_type."""
    side = json.load(open(side_path or (os.path.splitext(path)[0] + ".json")))
    mm = np.memmap(path, dtype=sample_format(side)[0], mode="r")
    return mm, side


def _to_c64(v, out_re, out_im):
    """Interleaved raw samples -> the two float32 halves, offset and scaled by their dtype (int16 unchanged, bit for bit)."""
    if v.dtype == np.uint8:
        out_re[:] = (v[0::2].astype(np.float32) - 127.5) * np.float32(1.0 / 127.5); out_im[:] = (v[1::2].astype(np.float32) - 127.5) * np.float32(1.0 / 127.5)
    else:
        out_re[:] = v[0::2]; out_im[:] = v[1::2]


def iq(mm, a, b):
    """Recorded samples a..b as complex64, with no wider intermediate (8 bytes per sample; the old form went through a
    complex128 temporary, 28 bytes per sample at peak).  int16 is used raw; u8 is (v - 127.5) / 127.5."""
    out = np.empty(b - a, np.complex64); v = mm[2 * a:2 * b]
    if v.dtype == np.uint8: _to_c64(v, out.real, out.imag)
    else: out.real = v[0::2]; out.imag = v[1::2]
    return out


class Source:
    """src(i, j) -> complex64 of RECORDED samples i..j.  For a memmap the bytes are read with pread from its file, so no
    mapped page stays in the process (a memmap's touched pages count in RSS; they are reclaimable, but the bound asserted in
    the selftest is of the process, so it reads through the page cache instead).  For an in-memory array it slices."""
    def __init__(self, mm):
        self.mm = mm; self.fd = None; self.off0 = 0; self.dt = np.dtype(getattr(mm, "dtype", np.int16)); self.bps = 2 * self.dt.itemsize
        fn = getattr(mm, "filename", None)
        if fn is not None:
            self.fd = os.open(fn, os.O_RDONLY); self.off0 = int(getattr(mm, "offset", 0) or 0)
    def __call__(self, i, j):
        n = max(0, j - i)
        if self.fd is None: return iq(self.mm, i, j)
        v = np.frombuffer(os.pread(self.fd, self.bps * n, self.off0 + self.bps * i), self.dt)
        out = np.empty(v.size // 2, np.complex64)
        if self.dt == np.uint8: _to_c64(v, out.real, out.imag)
        else: out.real = v[0::2]; out.imag = v[1::2]
        return out
    def close(self):
        if self.fd is not None: os.close(self.fd); self.fd = None
    def __del__(self): self.close()


def source(mm): return Source(mm)


RETUNE_QUANTUM = 8192         # samples lost by the Airspy on SOME airspy_set_freq calls, MEASURED exactly (8192.07, 8192.03) on
                              # TimeHat's Mini at 6 MS/s, 2026-12-18 (3 of 6 retunes); the R2 at 10 MS/s lost on every call
                              # (about 8,203 each over two; its quantum is not pinned).  A race between the control transfer
                              # and the bulk stream, silent to libairspy's dropped_samples.
LOCATE_TOL_NS = 500.0         # the winning assignment's comb-at-X D must be inside this (the bridge's error: tens of ns, a couple of
                              # hundred behind a ramping anchor; assignments differ by 8192 samples mod the cell = 5,958 ns at 6 MS/s) ...
LOCATE_MARGIN_NS = 2000.0     # ... and every rival outside this, or the loss is not LOCATED and the capture is refused. Was 100/1000 with
                              # test 4's closure in the score: the closure cannot discriminate assignments of a pair (test 3 fixes the
                              # pair's total) and carried gap 1's bridge error (+103 ns, TimeHat 18:45Z) as a floor; test 4 is now judged
                              # on the chosen record under its own tolerance
                              # The rivals' separation is set by the RATE: a wrong assignment moves X by 8192 samples, which is
                              # 87.38 cells at 6 MS/s (rival D 5.96 us) and 52.43 cells at 10 MS/s (6.7 us).  At a rate where
                              # 8192/fs is near a whole number of cells every candidate lands inside LOCATE_TOL and this test
                              # REFUSES: that is correct, so do not widen the margin to make a new rate pass (the lead, 12-18).
                              # A retune loss is read from test 3 only when its gap sits within test 3's OWN tolerance of
                              # -k x quantum (no second constant: 40 > 23.4 at 6 MS/s was a hole that let k = 0 through).
LOCATE_VERIFY_NS = 100.0      # the winner's comb-at-X D from its OWN build must agree with the analytic score to this, or the loss is
                              # not located (2026-12-20): the analytic shift is exact up to the fold grid's block choice (a few ns)
LOCATE_VERIFY_ALL = False     # True: build EVERY candidate as well and record its built score beside the analytic one (selftest only)
LOCATE_EDGE_BUILD = True      # a decision within LOCATE_VERIFY_NS of LOCATE_TOL or LOCATE_MARGIN is taken on BUILT scores (False: selftest control only)


def _wrap_cell_ns(v):
    c = CELL * 1e9; return float((v + c / 2) % c - c / 2)


def x_offsets(lost_at, segs, qn):
    """{segment i: samples lost before it} for an assignment {retune j (transition j -> j+1): blocks}, in segment order."""
    offsets, cum = {}, 0
    for g in segs:
        offsets[g["i"]] = cum; cum += lost_at.get(g["i"], 0) * qn
    return offsets


def locate_ambiguous(per_pair, segs, xd, fs, qn):
    """BY CONSTRUCTION, before any build (Caleb, 2026-12-20): comb-at-X sees an assignment only through each excursion's
    shift modulo the cell, so two assignments of a Q pair whose excursion shifts all differ by less than
    LOCATE_MARGIN_NS - LOCATE_TOL_NS mod the cell are told apart by NO comb: the winner's (at most LOCATE_TOL) plus that
    difference keeps the rival under LOCATE_MARGIN, which refuses.  Pairs are independent (an excursion's shift depends on
    its own pair only), so the capture is unlocatable iff SOME pair has a within-pair rival for EVERY composition.  At
    10 MS/s one 8192-block is 52.4288 cells and 7 blocks are 367.0016 cells, 25 ns from whole: a pair with 13 or more
    blocks around one excursion can never be located (MadHat's R2, 20:10Z on 12-20: [18, 2] blocks, 57 builds, 14 min).
    xd: the excursions with an anchor on each side (the only discriminators).  -> None, or the pair and an example."""
    lim = LOCATE_MARGIN_NS - LOCATE_TOL_NS
    for p, comps in enumerate(per_pair):
        if len(comps) < 2: continue
        xs = sorted({i for c in comps for i in xd if min(c) <= i <= max(c)})          # the pair's excursions: segments inside its retunes
        offs = [x_offsets(c, segs, qn) for c in comps]
        ex = None; every = True
        for a in range(len(comps)):
            riv = None
            for b in range(len(comps)):
                if a == b: continue
                d = [_wrap_cell_ns((offs[a][i] - offs[b][i]) / fs * 1e9) for i in xs]
                if all(abs(v) < lim for v in d): riv = (b, d); break
            if riv is None: every = False; break
            if ex is None: ex = {"a": {str(k): v for k, v in comps[a].items()}, "b": {str(k): v for k, v in comps[riv[0]].items()},
                                 "D_diff_ns": [round(v, 1) for v in riv[1]]}
        if every:
            return {"pair": p, "compositions": len(comps), "excursions": xs, "limit_ns": lim, "example": ex}
    return None


RETUNE_QUANTA = {"INT16_IQ": RETUNE_QUANTUM, "U8_IQ": None}
                              # by sample_type, standing for the DRIVER (libairspy int16, librtlsdr u8).  The RTL's is UNMEASURED: its
                              # natural unit is one USB transfer (32,768 samples at bbgld's buflen), and a loss there need not sit at a
                              # retune, so a counted loss on a U8_IQ capture is REFUSED by name, never located or corrected with 8192.
                              # What IS measured on the RTL is the retune SLIP below, which is deterministic and counted, not located.
RTL_RETUNE_SLIP = 2           # samples an RTL2832U stream LOSES on EVERY rtlsdr_set_center_freq in TUNER mode (direct 0), a call to the
                              # same frequency included and a gain write adding none.  MEASURED 2026-10-06 at 2.048 MS/s on BBG1
                              # (-981.8 ns per retune) and NANO1 (-984 to -989), where 2 samples are 976.6 ns, and 2026-12-20 at 2.4 MS/s
                              # on BBG0 (captures A, B, C on NewHat: -826.1, -829.1, -827.5 ns per retune, PPS -1.92 to -2.08 samples),
                              # where 2 samples are 833.3 ns: so it is SAMPLES, not a delay.  The remainder past exactly 2 is -8..+7 ns,
                              # mixed in sign, inside the receiver's rate wander across a 0.7 s gap.  Counted from the RECORD (a retune
                              # the sidecar says the worker made), never from a segment's position.  A MISCOUNT leaves whole samples
                              # in test 4's closure (417 ns each at 2.4 MS/s): where a mark rides the bridge, test 4's 50 ns refuses
                              # it; where every excursion has its own comb, test 4 is the cell-integer check and passes, and no mark
                              # moves (each segment's fine time is its own comb's).  Comb-minus-bridge cannot see an even miscount.
RTL_SLIP_RATES = (2.048e6, 2.4e6)   # the rates the slip is measured at; at any other rate the count is refused by name.  Direct sampling
                              # (direct 1 or 2) is refused too: "about 0" there is ONE dongle (BBG1, 2.048 MS/s, 10-06), the standing
                              # the 2-sample slip had before 2026-12-20 (the lead's review).


def retune_calls(g):
    """How many in-stream retunes the worker RECORDED before segment g's samples: an explicit 'retune_calls' if the record carries
    one; else the one-stream call record (bbgld_radio._session): call_count 0 with no PHC read around a call is the first segment,
    tuned before the stream started, anything else one set_center_freq.  None when the record says neither (refused, not guessed)."""
    if g.get("retune_calls") is not None: return int(g["retune_calls"])
    if "call_count" not in g: return None
    return 0 if (int(g["call_count"]) == 0 and g.get("phc_call_ns") is None) else 1


def rtl_retune_slip(side, fs, segs):
    """The counted slip of an RTL one-stream capture -> (offsets {segment i: samples lost before it}, record), or (None, why)."""
    d = side.get("direct")
    if d is None: return None, "retune slip: a U8_IQ capture whose sidecar has no 'direct': the RTL retune slip depends on the mode, and is not guessed"
    if int(d) != 0: return None, (f"retune slip: direct={int(d)} (direct sampling): the slip there is about 0 on ONE dongle (BBG1, 2.048 MS/s), "
                                  "not measured enough to count, so the capture is refused by name")
    if not any(abs(fs - r_) < 1.0 for r_ in RTL_SLIP_RATES):
        return None, (f"retune slip: {fs / 1e6:.4f} MS/s: the RTL retune slip ({RTL_RETUNE_SLIP} samples) is measured only at "
                      f"{[r_ / 1e6 for r_ in RTL_SLIP_RATES]} MS/s")
    calls = [retune_calls(g) for g in sorted(segs, key=lambda g: g["start"])]
    if any(c is None for c in calls): return None, "retune slip: a segment's record carries no retune call record (call_count / retune_calls): not counted"
    offsets, cum = {}, 0
    for g, c in zip(sorted(segs, key=lambda g: g["start"]), calls):
        cum += RTL_RETUNE_SLIP * c; offsets[g["i"]] = cum
    return offsets, {"per_retune_samples": RTL_RETUNE_SLIP, "direct": 0, "rate_hz": fs, "retune_calls": calls,
                     "offsets": {str(k): v for k, v in offsets.items()},
                     "basis": (f"counted: {RTL_RETUNE_SLIP} samples per recorded tuner-mode retune, MEASURED on BBG1 and NANO1 at 2.048 MS/s "
                               "(2026-10-06) and BBG0 at 2.4 MS/s (2026-12-20, captures A, B, C)")}
                              # ⚠ At 2.048 MS/s a cell is exactly 32 samples, so ANY lost transfer is a whole number of cells: invisible to
                              # the anchors' fine time; only tests 2 and 3 and the position guard see it (the record's transfer_mod_cell_ns).


def _q_anchor(src, a, b, o, fs, r=1.0):
    fam = folded_families(src, a, b, fs, top=3, r=r); off = fam[0][0]
    ser = fine_series(src, a, b, o, fs, off, r=r); fit = q_fit(ser, fs); fit.update(family_off_hz=off, family_db=fam[0][1], fold_r=float(r)); return fit


def _x_families(src, a, b, o, fs, H, r=1.0):
    """Every strong family at the excursion tune against the bridge H; -> (families, the best family's (t_s, D_s, coh) per block),
    D = comb fine time minus the bridge, unwrapped about its circular mean.  r: the receiver-vs-PHC rate across the excursion
    (the bracketing anchors' mean), for the rate-aware fold."""
    def one(off, a_, b_):
        s_ = fine_series(src, a_, b_, o, fs, off, r=r); d = (s_[:, 1] - np.array([H(t) for t in s_[:, 0] / fs]) + CELL / 2) % CELL - CELL / 2
        dm = np.angle(np.mean(np.exp(2j * np.pi * d / CELL))) * CELL / (2 * np.pi); d = dm + ((d - dm + CELL / 2) % CELL - CELL / 2)
        return {"coh": float(np.median(s_[:, 2])), "D_ns": float(np.median(d) * 1e9), "sd_ns": float(d.std() * 1e9), "n": int(d.size)}, np.c_[s_[:, 0] / fs, d, s_[:, 2]]
    fams = []; w = int(X_PREPASS_S * fs); bp, ap = min(b, a + w), max(a, b - w)      # the pre-pass spans: first and last second
    for off, lev in folded_families(src, a, b, fs, top=6, r=r):
        f1, _ = one(off, a, bp); f2, _ = one(off, ap, b) if ap > bp else (f1, None)
        drift = f2["D_ns"] - f1["D_ns"]
        fams.append({"off_hz": off, "power_db": lev, "coh": min(f1["coh"], f2["coh"]), "D_ns": 0.5 * (f1["D_ns"] + f2["D_ns"]),
                     "sd_ns": max(f1["sd_ns"], f2["sd_ns"], abs(drift) / 2), "sd_first_ns": f1["sd_ns"], "n": f1["n"] + (f2["n"] if ap > bp else 0), "D_drift_ns": drift,
                     "span_s": (bp - a + (b - ap if ap > bp else 0)) / fs, "prepass": True})
    best = pick_family(fams)
    if best is None: return fams, None
    full, ser = one(best["off_hz"], a, b); best.update(full); best["span_s"] = (b - a) / fs; best["prepass"] = False   # the pick: whole excursion
    return fams, ser


def pick_family(fams):
    """The family whose fine time the excursion uses: the most coherent; a tie (coherence within X_FAMILY_TIE_COH of the best) goes
    to the smallest |off_hz|.  Deterministic and stated, so the record never depends on list order (Survey, 12-18)."""
    if not fams: return None
    cmax = max(f["coh"] for f in fams); tied = [f for f in fams if f["coh"] >= cmax - X_FAMILY_TIE_COH]
    return min(tied, key=lambda f: abs(f["off_hz"]))


def family_ambiguity(fams, best):
    """Among families that would pass the gates on their own (coherence >= COH_MIN, raw sd under 4x the fit limit), the spread of D:
    two usable families that disagree by more than X_FIT_RMS_MAX_NS make the pick ambiguous (a sideband picked for the line)."""
    cands = [f for f in fams if f["coh"] >= COH_MIN and f["sd_ns"] < 4 * X_FIT_RMS_MAX_NS]
    spread = (max(f["D_ns"] for f in cands) - min(f["D_ns"] for f in cands)) if len(cands) > 1 else 0.0
    return {"candidates": [{"off_hz": round(f["off_hz"], 1), "coh": round(f["coh"], 3), "D_ns": round(f["D_ns"], 1), "sd_ns": round(f["sd_ns"], 1)} for f in cands],
            "D_spread_ns": spread, "ambiguous": spread > X_FIT_RMS_MAX_NS,
            "picked": {"off_hz": round(best["off_hz"], 1), "rule": ("highest coherence" if sum(1 for f in fams if f["coh"] >= best["coh"] - X_FAMILY_TIE_COH) == 1
                                                                   else f"coherence tie (within {X_FAMILY_TIE_COH}) to the smallest |off_hz|")}}


def fit_D(ser):
    """The in-X fine time: comb minus bridge per block, fitted by a robust low-order polynomial in time (degree by block count:
    3 from 150 blocks, 2 from 60, else 1; 4-MAD clipping, three passes).  -> dict, or None when fewer than 8 blocks survive."""
    t, d, c = ser[:, 0], ser[:, 1], ser[:, 2]; ok = c >= 0.5
    if ok.sum() < 8: return None
    deg = 3 if ok.sum() >= 150 else (2 if ok.sum() >= 60 else 1); tm = float(t[ok].mean())
    for _ in range(3):
        pcoef = np.polyfit(t[ok] - tm, d[ok], deg); res = d - np.polyval(pcoef, t - tm)
        sc = np.median(np.abs(res[ok] - np.median(res[ok]))) * 1.4826 + 1e-12; nk = ok & (np.abs(res) < 4 * sc)
        if nk.sum() < 8 or (nk == ok).all(): break
        ok = nk
    res = d[ok] - np.polyval(pcoef, t[ok] - tm); fitted = np.polyval(pcoef, t[ok] - tm); ok0 = c >= 0.5
    res_all = d[ok0] - np.polyval(pcoef, t[ok0] - tm)
    return {"deg": deg, "p": pcoef.tolist(), "t_mid": tm, "t0": float(t[ok][0]), "t1": float(t[ok][-1]), "n": int(ok.sum()), "n_blocks": int(t.size),
            "n_clipped": int(ok0.sum() - ok.sum()), "rms_all_ns": float(res_all.std() * 1e9), "rms_ns": float(res.std() * 1e9), "D_median_ns": float(np.median(d[ok]) * 1e9), "pp_ns": float((fitted.max() - fitted.min()) * 1e9),
            "D_ns_blocks": [round(float(v * 1e9), 1) for v in d], "coh_blocks_median": float(np.median(c)), "block_dt_s": float(np.median(np.diff(t))) if t.size > 1 else None}


def eval_D(ft, t):
    """The fitted comb-minus-bridge at time t (seconds of sample count), held at the ends outside the fitted span."""
    return float(np.polyval(ft["p"], min(max(t, ft["t0"]), ft["t1"]) - ft["t_mid"]))


def _compositions(k, m):
    """All ways to put k identical blocks into m ordered retunes."""
    if m == 1: yield (k,); return
    for first in range(k + 1):
        for rest in _compositions(k - first, m - 1): yield (first,) + rest


def solve(mm, side, device=None):
    _t0w, _t0c = time.perf_counter(), time.process_time()
    fs = float(side["rate_hz"]); segs = side["segments"]; st = int(SETTLE_S * fs); device = device or side.get("device")
    stype = side.get("sample_type"); fmt = sample_format(side)
    if getattr(mm, "dtype", None) is not None and np.dtype(mm.dtype) != np.dtype(fmt[0]):
        raise ValueError(f"the capture is {np.dtype(mm.dtype)} and the sidecar says {stype}: refusing to read one as the other")
    quantum = RETUNE_QUANTA[stype]; host = side.get("host"); edge_sep = PPS_EDGE_SEP_S.get(host)
    Q = [g for g in segs if (g.get("role") or "").upper().startswith("Q")]
    X = [g for g in segs if g not in Q]
    rec = {"wms_version": VERSION, "capture_id": side.get("capture_id"), "device": device, "rate_hz": fs,
           "fold_grid": fold_grid(fs)[0], "grid_origin": 0, "q": [], "x": [], "tests": {}, "why": [],
           "sample_type": stype, "retune_quantum": quantum, "host": host, "pps_edge_sep_s": edge_sep}
    te = side.get("transfer_expected")
    if te:   # a lost transfer's fine-time step, folded to +-half a cell: 0 means the anchors cannot see one (2.048 MS/s: always 0)
        m = (te / fs) % CELL; rec["transfer_mod_cell_ns"] = float(min(m, CELL - m) * 1e9)
    rec["wms_id"] = hashlib.sha256(f"{side.get('capture_id')}|{VERSION}|{fs}|{SETTLE_S}|{BLOCK}|{quantum}".encode()).hexdigest()[:24]
    tb, lat = read_bound(side); rec["read_latency"] = lat; src = source(mm)
    # ---- the RTL retune slip: COUNTED from the record before anything reads a true index (a refusal is recorded; the solve goes on
    # uncorrected so the record still carries every number)
    base, slip = {}, None
    if stype == "U8_IQ":
        base, slip = rtl_retune_slip(side, fs, segs)
        if base is None: rec["why"].append(slip); base, slip = {}, None
        else: rec["retune_slip"] = slip
    # ---- transport (tests 1, 2) from the sidecar
    tr = side.get("transport") or {}
    rec["tests"]["1_counts"] = tr.get("test1_counts", {"pass": False}); rec["tests"]["2_count_vs_phc"] = tr.get("test2_count_vs_phc", {"pass": False})
    rec["transport_verdict"] = tr.get("verdict"); rec["transport_why"] = tr.get("why")
    rec["transport_steps_samples"] = [st_.get("step_samples") for st_ in (tr.get("test2_count_vs_phc") or {}).get("steps", [])]   # a gate is data
    # ---- each Q: proof and rate (offset-independent)
    qinfo = []
    for g in Q:
        a, b = g["start"] + st, g["end"]; q = {"i": g["i"], "fc_hz": g["fc_hz"]}
        try: rate = comb_rate(src, a, b, fs)         # first, so the proof's slices are sized for the MEASURED rate (2026-12-20)
        except Exception as e: rate = {"ok": False, "why": f"{type(e).__name__}: {e}"}
        trusted = bool(rate["ok"]) and float(rate.get("sd_ppm", np.inf)) <= RATE_SD_SIZE_PPM      # else EPS_MAX sizes the proof
        q["proof"] = comb_proof(src, a, b, fs, eps=((rate["r"] - 1.0) if trusted else 0.0)); q["proof"]["eps_from_rate"] = trusted; q["rate"] = rate
        if not q["proof"]["present"]: rec["why"].append(f"Q{g['i']}: comb not proved {q['proof']['db']}"); rec["q"].append(q); continue
        if not q["rate"]["ok"]: rec["why"].append(f"Q{g['i']}: no rate ({q['rate']['why']})"); rec["q"].append(q); continue
        qinfo.append((g, a, b, q))

    # The heavy calls, memoized on what they actually depend on, so that locating a retune loss does not redo them per candidate
    # assignment (Caleb, 2026-12-18, from the lead's TimeHat timing: 75 s clean, 300 s with one block lost at each retune): a Q's
    # offset is FIXED across assignments (test 3 fixes each pair's total), so its anchor and PPS cell are computed once; the proof
    # at an X does not depend on the offset at all; and an X's series takes only k + 1 distinct offsets in a gap of k blocks.
    # Same function, same arguments -> the same value, so the records are bit-identical to the unmemoized build.
    import copy
    memo = {}
    def once(key, fn):
        if key not in memo: memo[key] = fn()
        return copy.deepcopy(memo[key])

    def build(offsets, why):
        """Everything that depends on the TRUE sample index (recorded index + samples lost before that segment): anchors,
        PPS cell, the second, tests 3-4, the excursions.  offsets: {segment i: lost samples before it}."""
        out = {"q": [], "x": [], "tests": {}}; qfits = []
        # the PHC bound on a TRUE index: from the least-delayed read, its own count made true (the samples lost before it), at the
        # anchors' median rate (2026-12-20).  The old bound counted recorded samples at the nominal rate, so every located loss
        # between that read and an edge moved the edge's bound EARLY by loss/fs (-2.35 ms on TimeHat Q4 after two 8192 losses)
        n0r = tb.n0; seg0 = next((g for g in segs if n0r < g["end"]), segs[-1] if segs else None)
        n0t = n0r + (offsets.get(seg0["i"], 0) if seg0 is not None else 0)
        rq = float(np.median([q0["rate"]["r"] for _, _, _, q0 in qinfo])) if qinfo else 1.0
        tbt = lambda s_true: tb.t0_ns + (s_true - n0t) * rq / fs * 1e9
        for g, a, b, q0 in qinfo:
            q = dict(q0); o = offsets.get(g["i"], 0)
            fit = once(("anchor", g["i"], o), lambda: _q_anchor(src, a, b, o, fs, q["rate"]["r"]))
            if fit["coh"] < COH_MIN: why.append(f"Q{g['i']}: fine-time coherence {fit['coh']:.2f} < {COH_MIN}")
            if fit["rms_ns"] > ANCHOR_RMS_MAX_NS: why.append(f"Q{g['i']}: anchor fit rms {fit['rms_ns']:.0f} ns > {ANCHOR_RMS_MAX_NS:.0f}: a drop or a step inside the anchor")
            q["anchor"] = fit; qfits.append(fit)
            pc = once(("pps", g["i"], o), lambda: pps_cell(src, a, b, o, fs, q["rate"]["r"], edge_sep_s=edge_sep)); q["pps"] = pc
            tau, _ = q_eval(fit, pc["edge_sample"] / fs); k = np.round((pc["edge_sample"] / fs - tau) / CELL)
            q["n_edge"] = float((tau + k * CELL) * fs)                      # TRUE index of the comb edge nearest the PPS edge
            q["pps_minus_edge_ns"] = float((pc["edge_sample"] - q["n_edge"]) / fs * 1e9)
            q["cell_margin_ns"] = float(CELL / 2 * 1e9 - abs(q["pps_minus_edge_ns"]))
            tb_ns = tbt(pc["edge_sample"]); frac = (tb_ns % 1e9) / 1e9; near = round(frac * 2) / 2; pos = frac - near
            q["second"] = {"t_upper_ns": int(tb_ns), "phc_s": int(tb_ns // 1e9) + (1 if near == 1.0 else 0), "edge_at": (0.0 if near in (0.0, 1.0) else 0.5),
                           "margin_s": float(SECOND_MARGIN_S - abs(pos)), "edge": ("whole" if near in (0.0, 1.0) else "half"),
                           "position_ms": float(pos * 1e3), "position_allowed_ms": [SECOND_POS_MIN_S * 1e3, SECOND_POS_MAX_S * 1e3]}
            if q["second"]["margin_s"] < 0: why.append(f"Q{g['i']}: edge {frac:.3f} s past the read bound, outside the second margin")
            elif not SECOND_POS_MIN_S <= pos <= SECOND_POS_MAX_S:
                why.append(f"Q{g['i']}: the chosen PPS edge sits {pos * 1e3:+.1f} ms from the {q['second']['edge']} second by the PHC reads (allowed "
                           f"{SECOND_POS_MIN_S * 1e3:+.0f} to {SECOND_POS_MAX_S * 1e3:+.0f} ms): not the PHC's own edge, or samples lost that the bound does not know")
            if pc["margin_db"] < 3.0: why.append(f"Q{g['i']}: PPS slot margin {pc['margin_db']:.1f} dB < 3")
            q["offset_samples"] = o; out["q"].append(q)
        qs = out["q"]; t3 = []
        for qa, qb in zip(qs, qs[1:]):
            dsec = (qb["second"]["phc_s"] + qb["second"]["edge_at"]) - (qa["second"]["phc_s"] + qa["second"]["edge_at"])
            if edge_sep == 0.5:     # the two edges exactly 0.5 s apart (PPS_EDGE_SEP_S): anchors may use either, and test 3 counts half seconds
                k2 = int(round(2 * dsec)); ka = k2 // 2 if k2 % 2 == 0 else k2 / 2
            else:
                ka = round(dsec)
                if qa["second"]["edge"] != qb["second"]["edge"]:
                    why.append(f"Q{qa['i']}/Q{qb['i']}: the anchors chose different PPS edges ({qa['second']['edge']}, {qb['second']['edge']}) and host "
                               f"{host!r} states no edge separation (PPS_EDGE_SEP_S)")
            r = 0.5 * (qa["rate"]["r"] + qb["rate"]["r"]); pred = ka * fs / r; got = qb["pps"]["edge_sample"] - qa["pps"]["edge_sample"]
            sd = fs * ka * max(qa["rate"]["sd_ppm"], qb["rate"]["sd_ppm"]) * 1e-6
            tol = max(PPS_EDGE_TOL_CELL * CELL * fs, 4 * sd, fs * ka * abs(qa["rate"]["r_ppm"] - qb["rate"]["r_ppm"]) * 1e-6)
            t3.append({"q": [qa["i"], qb["i"]], "seconds": ka, "gap_samples": float(got - pred), "tol_samples": float(tol), "pass": bool(abs(got - pred) <= tol),
                       "pps_margins_db": [qa["pps"]["margin_db"], qb["pps"]["margin_db"]]})
        out["tests"]["3_pps_vs_comb"] = {"pairs": t3, "pass": bool(t3) and all(p["pass"] for p in t3)}
        for g in X:
            a, b = g["start"] + st, g["end"]; o = offsets.get(g["i"], 0); xr = {"i": g["i"], "fc_hz": g["fc_hz"], "offset_samples": o,
                                                                                "gains": {k: g[k] for k in ("lna", "mixer", "vga", "gain_db") if k in g}}
            prev = [(j, q) for j, q in enumerate(qfits) if q["t1"] <= (a + o) / fs]; nxt = [(j, q) for j, q in enumerate(qfits) if q["t0"] >= (b + o) / fs]
            if not prev or not nxt:
                xr["carry"] = None; xr["fine_time"] = {"source": "count", "why": "no anchor on one side: a straight count from the nearest anchor"}
                xr["band_delay"] = {"source": "bridge", "ns": 0.0, "sd_ns": 30.0, "cal_id": None}; out["x"].append(xr); continue
            (jp, qp), (jn, qn) = prev[-1], nxt[0]
            H, moved = hermite(qp, qn); xr["carry"] = {"method": "bracket-hermite", "carry_s": qn["t0"] - qp["t1"], "cells_moved": moved, "bridge_q": [qs[jp]["i"], qs[jn]["i"]]}
            r_x = 0.5 * (qs[jp]["rate"]["r"] + qs[jn]["rate"]["r"])             # the receiver-vs-PHC rate across the excursion
            fams, ser = once(("xfam", g["i"], o, qs[jp]["offset_samples"], qs[jn]["offset_samples"]), lambda: _x_families(src, a, b, o, fs, H, r_x))
            best = pick_family(fams); xr["families"] = fams; xr["family_pick"] = family_ambiguity(fams, best)
            xr["comb_at_x"] = {"family_off_hz": best["off_hz"], "coh": best["coh"], "D_ns": best["D_ns"], "sd_ns": best["sd_ns"], "n": best["n"], "present": best["coh"] >= COH_MIN}
            xr["proof"] = once(("proof_x", g["i"]), lambda: comb_proof(src, a, b, fs, min_db=PROOF_MIN_DB_X, eps=r_x - 1.0))   # RULE 1 at the excursion tune: notched, median grid against rivals
            # ---- the X's fine time: its OWN comb edges where they are proven and agree with the bridge, else the bridge (Bob's go, 12-18)
            ft = fit_D(ser) if ser is not None else None; why_x = []
            if not xr["comb_at_x"]["present"]: why_x.append(f"family coherence {best['coh']:.2f} < {COH_MIN}")
            if not xr["proof"]["present"]:
                pdb = xr["proof"]["db"]; rival = max([v for k, v in pdb.items() if k in xr["proof"]["judged_rivals"]] or [-99.0])
                why_x.append(f"comb not proven at {g['fc_hz'] / 1e6:.3f} MHz: 64k {pdb.get(64000, -99):.1f} dB (floor {PROOF_MIN_DB_X:.1f}), best rival {rival:.1f} dB (needs +3)")
            if xr["family_pick"]["ambiguous"]:
                why_x.append(f"family ambiguous: {len(xr['family_pick']['candidates'])} usable families spread {xr['family_pick']['D_spread_ns']:.0f} ns in D > {X_FIT_RMS_MAX_NS:.0f}")
            if ft is None: why_x.append(f"{int((ser[:, 2] >= 0.5).sum()) if ser is not None else 0} of {ser.shape[0] if ser is not None else 0} blocks coherent, need 8")
            else:
                if abs(ft["D_median_ns"]) * 1e-9 > X_BRIDGE_AGREE_S: why_x.append(f"comb minus bridge {ft['D_median_ns']:.0f} ns: beyond a quarter cell of the bridge")
                if ft["rms_ns"] > X_FIT_RMS_MAX_NS: why_x.append(f"in-X fit rms {ft['rms_ns']:.0f} ns > {X_FIT_RMS_MAX_NS:.0f}")
                if ft["rms_all_ns"] > X_FIT_RMS_MAX_NS and ft["n_clipped"]:         # the clipped points carry a step the survivors hide
                    why_x.append(f"in-X fit rms over ALL blocks {ft['rms_all_ns']:.0f} ns > {X_FIT_RMS_MAX_NS:.0f} ({ft['n_clipped']} clipped): a step inside the excursion")
                elif ft["n_clipped"] > X_FIT_CLIP_MAX * (ft["n"] + ft["n_clipped"]):
                    why_x.append(f"in-X fit clipped {ft['n_clipped']} of {ft['n'] + ft['n_clipped']} blocks (rms over all {ft['rms_all_ns']:.0f} ns): a step inside the excursion")
            if ft is not None:
                xr["fine_time"] = dict(ft, source=("comb_at_X" if not why_x else "bridge"), bridge_disagreement_ns=ft["D_median_ns"], why=why_x,
                                       summary=(f"comb_at_X: family {best['off_hz']:+.0f} Hz coh {best['coh']:.2f}, comb minus bridge median {ft['D_median_ns']:+.1f} ns, "
                                                f"fit deg {ft['deg']} rms {ft['rms_ns']:.1f} ns over {ft['n']} blocks ({ft['n_clipped']} clipped), pp {ft['pp_ns']:.1f} ns"
                                                if not why_x else "bridge: " + "; ".join(why_x)))
            else:
                xr["fine_time"] = {"source": "bridge", "why": why_x, "D_ns_blocks": [], "n": 0}
            # the per-tune constant, RECORDED as a band-delay measurement with its conditions: comb minus bridge INCLUDES the
            # bridge's own error (tens of ns across 13 s on the Mini, 12-18), so it is a record, not a calibration
            xr["band_delay_measured"] = {"comb_minus_bridge_ns": (ft or {}).get("D_median_ns"), "sd_ns": best["sd_ns"], "n": best["n"], "fc_hz": g["fc_hz"],
                                         "gains": xr["gains"], "includes": "the bridge's error across the excursion", "cal_id": None}
            out["x"].append(xr)
        # ---- test 4 on EVERY consecutive anchor pair (the first gap was never tested before 12-18): the gap's phase from both
        # end rates (trapezoid), each one-sided prediction recorded; the tolerance is the cell-integer check where every X in
        # the gap has its own comb fine time, and CLOSURE_TOL_NS where a mark in the gap rides the bridge
        t4 = []
        for i in range(1, len(qfits)):
            qa_, qb_ = qfits[i - 1], qfits[i]; pa, ra = q_eval(qa_, qa_["t1"]); pb, rb = q_eval(qb_, qb_["t0"]); h = qb_["t0"] - qa_["t1"]
            wrap = lambda v: float((((v) + CELL / 2) % CELL - CELL / 2) * 1e9)
            trap, left, right = wrap(pb - (pa + 0.5 * (ra + rb) * h)), wrap(pb - (pa + ra * h)), wrap(pb - (pa + rb * h))
            inx = [x for x in out["x"] if (x.get("carry") or {}).get("bridge_q") == [qs[i - 1]["i"], qs[i]["i"]]]
            rides = [x["i"] for x in inx if x.get("fine_time", {}).get("source") != "comb_at_X"]
            tol = CLOSURE_TOL_NS if (rides or not inx) else CLOSURE_INT_TOL_NS
            t4.append({"q": [qs[i - 1]["i"], qs[i]["i"]], "gap_s": float(h), "closure_ns": trap, "left_ns": left, "right_ns": right,
                       "rate_change_ppb": float((rb - ra) * 1e9), "x_on_bridge": rides, "tol_ns": tol, "pass": bool(abs(trap) <= tol)})
        out["tests"]["4_closure"] = {"pairs": t4, "triples": t4, "pass": all(p["pass"] for p in t4) if t4 else None}
        return out

    def pps_edge_sample(q): return q["pps"]["edge_sample"]
    why0 = []; r0 = build(base, why0)
    # ---- a RETUNE LOSS: test 3 short by a whole number of quanta -> locate the blocks among the retunes by the comb at X / closure
    t3 = r0["tests"]["3_pps_vs_comb"]["pairs"]; chosen, corr = r0, None
    # QN: the measured quantum where there is one; on a U8_IQ capture (none measured) a loss never reaches the location below, and
    # QN is only the unit of the floor-shift warning: one USB transfer
    QN = quantum or int(side.get("transfer_expected") or RETUNE_QUANTUM)
    if t3 and not r0["tests"]["3_pps_vs_comb"]["pass"] and quantum is None:
        rec["why"].append(f"test 3: {[round(p['gap_samples'], 1) for p in t3 if not p['pass']]} samples off the comb's count on a {stype} capture"
                          + (f" after the counted retune slip ({slip['per_retune_samples']} per retune)" if slip else "") +
                          ": a loss of any other size is UNMEASURED on this receiver (RETUNE_QUANTA), so it is neither located nor corrected")
    elif t3 and not r0["tests"]["3_pps_vs_comb"]["pass"]:
        ks = [int(round(-p["gap_samples"] / QN)) for p in t3]
        quantised = sum(ks) > 0 and all(k >= 0 and abs(p["gap_samples"] + k * QN) <= p["tol_samples"] for p, k in zip(t3, ks))
        if not quantised:
            rem = [round(p["gap_samples"] + k * QN, 1) for p, k in zip(t3, ks)]
            rec["why"].append(f"test 3: {[round(p['gap_samples'], 1) for p in t3 if not p['pass']]} samples short: NOT a whole number of "
                              f"{QN}-sample retune losses (remainder {rem} samples against {[round(p['tol_samples'], 1) for p in t3]}): "
                              "a different loss, or a device with another block size")
        else:
            qi = [q["i"] for q in r0["q"]]; cands = []
            # retunes between consecutive Q: the segment transitions i -> i+1 ... ; each pair's k blocks spread over its retunes
            per_pair = []
            for (qa_i, qb_i), k in zip(zip(qi, qi[1:]), ks):
                retunes = list(range(qa_i, qb_i)); per_pair.append([dict(zip(retunes, c)) for c in _compositions(k, len(retunes))])
            import itertools
            for combo in itertools.product(*per_pair):
                lost_at = {}
                for d in combo: lost_at.update(d)                      # retune j (transition j -> j+1) lost lost_at[j] blocks
                cands.append({"lost_at": {str(k_): v for k_, v in lost_at.items()}, "offsets": x_offsets(lost_at, segs, QN)})
            # (b) BY CONSTRUCTION first (2026-12-20): an assignment no comb can tell from a rival is refused before any build
            xd = [g["i"] for g in X if any(q < g["i"] for q in qi) and any(q > g["i"] for q in qi)]
            amb = locate_ambiguous(per_pair, segs, xd, fs, QN) if len(cands) > 1 else None
            nbuild = 0
            if amb is not None:
                ex = amb["example"]
                rec["why"].append(f"retune loss of {ks} x {QN} cannot be LOCATED by construction: at {fs / 1e6:g} MS/s every one of the "
                                  f"{amb['compositions']} assignments of Q pair {amb['pair']} has a rival whose excursion shift differs by less "
                                  f"than {amb['limit_ns']:.0f} ns mod the cell (e.g. {ex['a']} vs {ex['b']}: {ex['D_diff_ns']} ns), so no comb can choose")
            else:
                # (a) the score of EVERY assignment from ONE build (2026-12-20): comb-at-X sees an assignment only through each
                # excursion's offset, and D moves by exactly that offset / fs mod the cell (the anchors' offsets, so the bridges,
                # are the same for every assignment: test 3 fixed each pair's total).  The winner is then BUILT and its own D must
                # agree with the analytic score (LOCATE_VERIFY_NS).  Was one full build per assignment: 57 for [18, 2] (14 min)
                # c0, never "base": solve's outer `base` (the RTL retune-slip offsets) is what a refused record reports below (Survey)
                c0 = cands[0]; wb = []; rb = build(c0["offsets"], wb); nbuild += 1
                # which excursions discriminate is taken from the base build ONLY: comb presence at X (a coherence median) does not
                # depend on the shift, which the all-candidate agreement on real captures supports (<= 0.2 ns, MadHat 12-18); if it
                # ever did, the winner's own build below is the only guard, and it refuses on disagreement (the lead's review)
                dbase = {x["i"]: x["comb_at_x"]["D_ns"] for x in rb["x"] if x.get("comb_at_x", {}).get("present")}
                cl = [abs(t["closure_ns"]) for t in rb["tests"]["4_closure"]["pairs"]]
                gap_after = [p["gap_samples"] for p in rb["tests"]["3_pps_vs_comb"]["pairs"]]
                for c in cands:
                    dx = {i: _wrap_cell_ns(d0 + (c["offsets"][i] - c0["offsets"][i]) / fs * 1e9) for i, d0 in dbase.items()}
                    # comb-at-X ASSIGNS (a wrong assignment moves X by 8192 samples, not a whole number of cells); test 4 only CHECKS
                    # the total between consecutive Q, which test 3 already fixed, so it is the same for every assignment of one pair
                    # and never chooses between them; it is recorded beside the score and judged on the chosen record
                    c.update(score_ns=(max(abs(v) for v in dx.values()) if dx else None), D_ns=dx, discriminator=("comb_at_X" if dx else "none"),
                             closure_ns=(max(cl) if cl else None), gap_after=gap_after, score_method="analytic")
                    if c is c0: c.update(r=rb, why=wb, score_method="built", score_built_ns=c["score_ns"])
                    elif LOCATE_VERIFY_ALL:
                        wv = []; rv = build(c["offsets"], wv); nbuild += 1
                        dv = [abs(x["comb_at_x"]["D_ns"]) for x in rv["x"] if x.get("comb_at_x", {}).get("present")]
                        c["score_built_ns"] = max(dv) if dv else None
                def built(c):
                    nonlocal nbuild
                    if "r" not in c:
                        w = []; c["r"] = build(c["offsets"], w); c["why"] = w; nbuild += 1
                    dv = [abs(x["comb_at_x"]["D_ns"]) for x in c["r"]["x"] if x.get("comb_at_x", {}).get("present")]
                    c["score_built_ns"] = max(dv) if dv else None
                    return c
                scored = [c for c in cands if c["score_ns"] is not None]
                if len(cands) == 1:
                    # one retune between the Q pair (a Q -> Q plan): test 3 alone places the blocks; nothing to choose
                    win = cands[0]; win["discriminator"] = "unique"
                    if win["score_ns"] is not None and win["score_ns"] > LOCATE_TOL_NS:
                        rec["why"].append(f"retune loss of {ks} x {QN} at the only retune does not close on the comb at X: {win['score_ns']:.0f} ns")
                    else: chosen, corr = win["r"], win; why0 = win["why"]
                elif not any(c["discriminator"] == "comb_at_X" for c in scored):
                    rec["why"].append(f"retune loss of {ks} x {QN} samples cannot be LOCATED among {len(cands)} assignments: no coherent comb at any "
                                      "excursion (test 4 checks the total between Q and cannot assign it)")
                else:
                    scored.sort(key=lambda c: c["score_ns"]); win = scored[0]; rest = scored[1:]
                    # NEAR A BOUND, decide on BUILT scores (the lead's review, 12-20): the analytic score is good to a few ns, so a
                    # winner within LOCATE_VERIFY_NS of LOCATE_TOL, or a rival within it of LOCATE_MARGIN, is BUILT and its own D
                    # decides -- the old loop's rule for the same candidates, so new and old agree by construction, not only on
                    # the captures tried.  Far from both bounds the analytic score decides; at most a few extra builds, at the edge
                    if LOCATE_EDGE_BUILD:
                        if win["score_ns"] <= LOCATE_TOL_NS + LOCATE_VERIFY_NS: built(win)
                        if rest and rest[0]["score_ns"] >= LOCATE_MARGIN_NS - LOCATE_VERIFY_NS:
                            for c in rest:
                                if c["score_ns"] < LOCATE_MARGIN_NS + LOCATE_VERIFY_NS: built(c)
                    sc = lambda c: c["score_built_ns"] if c.get("score_built_ns") is not None else c["score_ns"]
                    off = [c for c in [win] + rest if c.get("score_built_ns") is not None and abs(c["score_built_ns"] - c["score_ns"]) > LOCATE_VERIFY_NS]
                    win_s = sc(win); rival = min([sc(c) for c in rest] or [float("inf")])
                    if off:
                        rec["why"].append(f"retune loss of {ks} x {QN} not located: the analytic score is off its own build by more than "
                                          f"{LOCATE_VERIFY_NS:.0f} ns for {[c['lost_at'] for c in off]} "
                                          f"({[(round(c['score_ns']), round(c['score_built_ns'])) for c in off]} ns)")
                    elif win_s > LOCATE_TOL_NS or rival < LOCATE_MARGIN_NS:
                        rec["why"].append(f"retune loss of {ks} x {QN} not located: best assignment {win['lost_at']} leaves comb-at-X D {win_s:.0f} ns "
                                          f"(bound {LOCATE_TOL_NS:.0f}), next {rival:.0f} ns (needs {LOCATE_MARGIN_NS:.0f})")
                    else:
                        built(win); dv = win["score_built_ns"]
                        if dv is None or abs(dv - win["score_ns"]) > LOCATE_VERIFY_NS or dv > LOCATE_TOL_NS:
                            rec["why"].append(f"retune loss of {ks} x {QN} not located: the winner {win['lost_at']}'s own build gives comb-at-X D "
                                              f"{dv if dv is None else round(dv)} ns against the analytic {win['score_ns']:.0f} ns (agree to {LOCATE_VERIFY_NS:.0f}, "
                                              f"bound {LOCATE_TOL_NS:.0f})")
                        else:
                            chosen, corr = win["r"], win; why0 = win["why"]
                            if rest:
                                rc_ = min(rest, key=sc); win["rival_ns"] = sc(rc_)
                                win["rival_method"] = "built" if rc_.get("score_built_ns") is not None else "analytic"
            rec["retune_loss"] = {"quantum": QN, "blocks_per_pair": ks, "gap_samples": [p["gap_samples"] for p in t3], "builds": nbuild,
                                  "by_construction": amb, "score_method": ("none: refused by construction" if amb is not None else
                                                                           "analytic from one build, the winner built and checked"),
                                  "candidates": [{"lost_at": c["lost_at"], "score_ns": c.get("score_ns"), "score_built_ns": c.get("score_built_ns"),
                                                  "closure_ns": c.get("closure_ns"), "discriminator": c.get("discriminator"),
                                                  "gap_after": c.get("gap_after")} for c in cands]}
    rec["why"].extend(why0); rec["q"], rec["x"] = chosen["q"], chosen["x"]; rec["tests"].update(chosen["tests"])
    rec["segment_offsets"] = {str(g["i"]): (corr["offsets"][g["i"]] if corr else base.get(g["i"], 0)) for g in segs}; rec["segments"] = segs
    if not rec["tests"]["3_pps_vs_comb"]["pass"] and not any(w.startswith("test 3") or "retune loss" in w for w in rec["why"]):
        rec["why"].append("test 3: " + ("no Q pair" if not t3 else f"{[round(p['gap_samples'], 1) for p in rec['tests']['3_pps_vs_comb']['pairs'] if not p['pass']]} samples"))
    t4 = rec["tests"]["4_closure"]["triples"]
    if t4 and not rec["tests"]["4_closure"]["pass"]: rec["why"].append(f"test 4: closure {[round(p['closure_ns'], 1) for p in t4 if not p['pass']]} ns")
    # ---- the transport verdict: a FAIL that the located retune loss EXPLAINS is recorded, not fatal; anything else is
    if tr.get("verdict") != "PASS":
        t1ok = (tr.get("test1_counts") or {}).get("pass", False); explained = False
        t3ok = bool(t3) and rec["tests"]["3_pps_vs_comb"]["pass"]
        if corr is None and t1ok and t3ok:
            # NO loss located and test 3 PASSES: every sample between the first and last PPS edge is accounted for, so a
            # test-2 step at a retune INSIDE the Q bracket is the delivery floor moving, by measurement, not lost samples.
            # MEASURED on TimeHat's first RAM-spooled production cycle (2026-12-18 14:55Z, Mini, 6 MS/s): a 3,519-sample
            # step at Q -> X-fm with test 3 passing to 23 samples over the 18 s span; refused by the gate below before this
            # branch existed.  A stepped retune OUTSIDE the bracket is covered by no comb test: fatal.
            steps = (tr.get("test2_count_vs_phc") or {}).get("steps", [])
            qi_all = [q["i"] for q in r0["q"]]; lo, hi = (min(qi_all), max(qi_all)) if qi_all else (None, None)
            tol2 = float((tr.get("test2_count_vs_phc") or {}).get("tol_samples") or 0)
            resid = [(st_["from"], float(st_["step_samples"]), 0, float(st_["step_samples"])) for st_ in steps]
            rec["transport_step_residual_samples"] = [{"retune": a, "logged": b, "located": c, "residual": d, "covered_by_test3": (lo is not None and lo <= a < hi)}
                                                      for a, b, c, d in resid]
            uncovered = [(a, round(b)) for a, b, c, d in resid if abs(d) > tol2 and not (lo is not None and lo <= a < hi)]
            if steps and not uncovered:
                explained = True
                rec["transport_explained"] = (f"test 2 steps {[round(b) for _, b, _, _ in resid]} with NO loss: test 3 passes "
                                              f"({[round(p_['gap_samples'], 1) for p_ in t3]} of {[round(p_['tol_samples'], 1) for p_ in t3]} samples) across the Q{lo}..Q{hi} "
                                              "bracket that holds every stepped retune, so the steps are the delivery floor moving, not lost samples")
                big = [(a, round(d)) for a, b, c, d in resid if abs(d) >= QN / 2]
                if big: rec["transport_floor_shift_warning"] = f"delivery-floor shift of half a quantum or more at retunes {big} (samples): not lost samples (test 3 counts those), but large"
            else:
                rec["why"].append(f"transport FAIL not explained: steps {uncovered} (retune, logged samples) at retunes outside the Q bracket Q{lo}..Q{hi}, which no comb test counts")
        elif corr is not None and t1ok:
            # VERIFIED, not asserted: each logged test-2 step must equal the blocks located at THAT retune x quantum, within
            # test 3's tolerance (a 50,000-sample step with one located block is NOT explained; the lead's review)
            # A logged step is lost samples PLUS any change in the delivery-latency floor at that retune (MEASURED on the R2
            # at 10 MS/s: steps 12,716 and 7,684 for 8192 lost at each, so the floor moved +4,524 and -508).  Test 3 counts
            # the samples between two PPS edges against the comb, so it measures the loss between the first and last Q
            # EXACTLY and no step at a retune inside that bracket can hide a block from it: those steps are explained by
            # the located loss, and the residual (logged - located) is the floor shift, recorded, and flagged when it is
            # half a quantum or more.  A step at a retune OUTSIDE the Q bracket is covered by no comb test: fatal.
            steps = (tr.get("test2_count_vs_phc") or {}).get("steps", [])
            qi_all = [q["i"] for q in r0["q"]]; lo, hi = (min(qi_all), max(qi_all)) if qi_all else (None, None)
            pred_steps = {str(st_["from"]): corr["lost_at"].get(str(st_["from"]), 0) * QN for st_ in steps}
            resid = [(st_["from"], float(st_["step_samples"]), pred_steps[str(st_["from"])], float(st_["step_samples"]) - pred_steps[str(st_["from"])]) for st_ in steps]
            rec["transport_step_residual_samples"] = [{"retune": a, "logged": b, "located": c, "residual": d, "covered_by_test3": (lo is not None and lo <= a < hi)}
                                                      for a, b, c, d in resid]
            uncovered = [(a, round(b)) for a, b, c, d in resid if not (lo is not None and lo <= a < hi) and abs(d) > max(p_["tol_samples"] for p_ in t3)]
            if steps and not uncovered:
                explained = True
                rec["transport_explained"] = (f"test 2 steps {[round(b) for _, b, _, _ in resid]} = the located retune loss {corr['lost_at']} x {QN} "
                                              f"plus a delivery-floor shift of {[round(d) for *_, d in resid]} samples; every stepped retune lies between Q{lo} and Q{hi}, "
                                              "where test 3 counts the loss exactly")
                big = [(a, round(d)) for a, b, c, d in resid if abs(d) >= QN / 2]
                if big: rec["transport_floor_shift_warning"] = f"delivery-floor shift of half a quantum or more at retunes {big} (samples): not lost samples (test 3 counts those), but large"
            else:
                rec["why"].append(f"transport FAIL not explained: steps {uncovered} (retune, logged samples) at retunes outside the Q bracket Q{lo}..Q{hi}, which no comb test counts")
        if not explained and not any(w.startswith("transport FAIL not explained") for w in rec["why"]):
            rec["why"].append(f"transport {tr.get('verdict')}: {tr.get('why')}")
    # ---- per-excursion records: band delay and the retune correction in the agreed shape
    for xr in rec["x"]:
        if xr.get("carry") is None: continue
        best = xr["comb_at_x"]; bd = (BAND_DELAY.get(device) or {}).get(xr["fc_hz"]); own = xr.get("fine_time", {}).get("source") == "comb_at_X"
        # with the X's OWN comb as fine time, the X band's delay is common to comb and signal and cancels (0.0, source comb_at_X,
        # the arms' contract); a mark that rides the bridge needs the carried calibration, or carries the 50 ns bound
        xr["band_delay"] = ({"source": "comb_at_X", "ns": 0.0, "sd_ns": max(1.0, best["sd_ns"] / np.sqrt(max(best["n"], 1))), "cal_id": None} if own
                            else {"source": "cal", "ns": bd["ns"], "sd_ns": bd["sd_ns"], "cal_id": bd["cal_id"], "gains": bd["gains"]} if bd and cal_applies(bd, xr.get("gains"))
                            else {"source": "assumed0", "ns": 0.0, "sd_ns": 50.0, "cal_id": None, "bound": "unmeasured; 50 ns assumed; the mark rides the bridge",
                                  **({"cal_not_applied": f"{bd['cal_id']} is at gains {bd['gains']}, this segment at {xr.get('gains')}"} if bd else {})})
        o = xr["offset_samples"]; closure = best["D_ns"] if best["present"] else (t4[0]["closure_ns"] if t4 else None)
        if corr is None and slip:
            g3 = max([abs(p["gap_samples"]) for p in rec["tests"]["3_pps_vs_comb"]["pairs"]] or [0.0])
            xr["retune_correction"] = {"method": "count-slip", "samples": o, "ns": o / fs * 1e9, "sd_ns": g3 / fs * 1e9, "closure_ns": closure, "cal_id": None,
                                       "discriminator": "record", "per_retune_samples": slip["per_retune_samples"],
                                       "basis": slip["basis"] + f"; checked in THIS capture by test 3 (worst {g3:.2f} samples after the count) and test 4"}
        elif corr is None:
            xr["retune_correction"] = {"method": "none", "samples": 0, "ns": 0.0, "sd_ns": 0.0, "closure_ns": closure, "cal_id": None,
                                       "discriminator": "none", "basis": "test 3 within tolerance: no retune loss in this capture"}
        else:
            resid = max(abs(p["gap_samples"] + k * QN) for p, k in zip(t3, ks))
            xr["retune_correction"] = {"method": "count", "samples": o, "ns": o / fs * 1e9, "sd_ns": resid / fs * 1e9, "closure_ns": closure, "cal_id": None,
                                       "discriminator": corr["discriminator"], "lost_at": corr["lost_at"], "quantum": QN,
                                       "basis": f"measured in THIS capture: test 3 short by {ks} x {QN}, located at retunes {corr['lost_at']} "
                                                f"by {corr['discriminator']} ({corr.get('score_built_ns', corr['score_ns']) if corr.get('score_built_ns', corr['score_ns']) is not None else float('nan'):.0f} ns built; "
                                                f"next candidate {corr.get('rival_ns', float('nan')):.0f} ns {corr.get('rival_method', '')})".replace(" )", ")")}
    rec["verdict"] = "PASS" if not rec["why"] else "FAIL"
    # The solve's own cost, in the record, so every host reports it every cycle: wall against CPU tells arithmetic from waiting
    # (MadHat, 2026-12-18: 18 min wall on a solve whose arithmetic is 2 to 4 min of one Pi core, the process at 54 to 62 % CPU).
    rec["solve_wall_s"] = round(time.perf_counter() - _t0w, 2); rec["solve_cpu_s"] = round(time.process_time() - _t0c, 2)
    src.close()
    return rec


def true_index(rec, n):
    """A RECORDED sample index -> the true count (recorded + samples lost before its segment)."""
    offs = rec.get("segment_offsets", {}); segs = rec.get("segments")
    if not offs or not segs: return n
    for g in segs:
        if g["start"] <= n < g["end"]: return n + offs[str(g["i"])]
    return n


def _segment_of(rec, n):
    for g in rec.get("segments") or []:
        if g["start"] <= n < g["end"]: return g
    return None


def _phi_of(rec, nt, seg):
    """The unwrapped comb fine time Phi(t) at true index nt (seconds of sample count) and the anchor it is continuous with:
    inside a Q its own fit; inside an X the Hermite bridge from the previous anchor plus, where the X's own comb supplies the
    fine time, the fitted comb-minus-bridge; -> (phi, reference q, source) or None where no bridge exists."""
    fs = rec["rate_hz"]; t = nt / fs; qs = {q["i"]: q for q in rec["q"] if "anchor" in q}
    if seg is not None and (seg.get("role") or "").upper().startswith("Q") and seg["i"] in qs:
        q = qs[seg["i"]]; return q_eval(q["anchor"], t)[0], q, "anchor"
    xr = next((x for x in rec.get("x", []) if seg is not None and x["i"] == seg["i"]), None)
    if xr is None or not (xr.get("carry") or {}).get("bridge_q"): return None
    ip, inx = xr["carry"]["bridge_q"]; qp, qn = qs[ip], qs[inx]; H, _ = hermite(qp["anchor"], qn["anchor"]); phi = H(t)
    ft = xr.get("fine_time") or {}
    if ft.get("source") == "comb_at_X": return phi + eval_D(ft, t), qp, "comb_at_X"
    return phi, qp, "bridge"


def t_of(rec, n):
    """PHC time of RECORDED sample n: (whole PHC seconds, fraction).  T(n) = T(anchor edge) + (t - t_edge) - (Phi(t) - Phi(t_edge)),
    t the sample count in nominal seconds and Phi the unwrapped comb fine time: inside a Q from its fit, inside an X from the X's
    OWN comb edges on the bridge's cell integer (fine_time.source comb_at_X), else from the bridge.  The cell from the PPS, the
    second from the reads, the retune loss before n added.  Valid only on a PASS.  Before 2026-12-18 this was a straight count
    from the nearest anchor at that anchor's mean rate (t_of_count), which across a 13 s excursion carried the clock's wander
    and jumped where the nearest anchor changed."""
    nt = true_index(rec, n); seg = _segment_of(rec, n); got = _phi_of(rec, nt, seg) if seg is not None else None
    if got is None: return t_of_count(rec, n)
    phi, q, _ = got; fs = rec["rate_hz"]; t_edge = q["n_edge"] / fs; phi_edge = q_eval(q["anchor"], t_edge)[0]
    # whole seconds stay an INT: a float64 at 1.2e9 s resolves only 238 ns (memory ns-timing-arithmetic-traps)
    dt = q["second"]["edge_at"] + (nt / fs - t_edge) - (phi - phi_edge); w = int(np.floor(dt)); return q["second"]["phc_s"] + w, dt - w


def rate_at(rec, n, n2=None, h_s=0.05):
    """The receiver-vs-PHC rate r (samples per PHC second = rate_hz / r, comb_rate's convention) at RECORDED sample n, or its
    MEAN over [n, n2) when n2 is given (both in one segment): from the fine-time model t_of uses, dT/dt = 1 - Phi'(t), so
    r = 1 - Phi' (the anchor's walk inside a Q, the bridge's derivative plus comb-minus-bridge inside an X).  -> dict
    {r, source, segment}.  Valid only on a PASS.
    WHY (2026-12-20, MEASURED on TimeHat): comb_rate reads r from the FIRST 2^21 samples of an anchor (0.35 s at 6 MS/s) while
    the Mini's rate drifts through a capture, so the nearest anchor's comb_rate missed the rate at the stream's first anchor by
    -50 to -60 ppb and the arms' frame rates by as much (HD, converted at Q0); with the walk interpolated to the mark, RF12 and HD
    matched truth's PHC rate to 2-4 ppb on 90 captures.  Where no bridge exists, the nearest anchor's comb_rate (source 'count')."""
    seg = _segment_of(rec, n); fs = float(rec["rate_hz"])
    if seg is not None and n2 is not None and not (seg["start"] <= n2 - 1 < seg["end"]):
        raise ValueError(f"rate_at: [{n}, {n2}) is not inside one segment")
    def phi(m):
        got = _phi_of(rec, true_index(rec, m), seg) if seg is not None else None
        return None if got is None else (got[0], got[2])
    if n2 is not None:
        a, b = phi(n), phi(n2 - 1)
        if a is not None and b is not None and n2 - 1 > n:
            dt = (n2 - 1 - n) / fs; return {"r": float(1.0 - (b[0] - a[0]) / dt), "source": a[1], "segment": seg["i"], "span_s": dt}
    else:
        h = max(1, int(h_s * fs)); lo, hi = max(seg["start"], n - h) if seg else n, min(seg["end"] - 1, n + h) if seg else n
        a, b = (phi(lo), phi(hi)) if hi > lo else (None, None)
        if a is not None and b is not None:
            return {"r": float(1.0 - (b[0] - a[0]) / ((hi - lo) / fs)), "source": a[1], "segment": seg["i"]}
    nt = true_index(rec, n)
    q = min([q for q in rec["q"] if "second" in q], key=lambda q: abs(q["pps"]["edge_sample"] - nt))
    return {"r": float(q["rate"]["r"]), "source": "count", "segment": (seg or {}).get("i"), "q": q["i"]}


def t_of_count(rec, n):
    """The pre-2026-12-18 model: a straight count from the NEAREST anchor's edge at that anchor's harmonic-fit rate.  Kept for the
    comparison the record promises (both fine times for the first weeks) and as the fallback where no bridge exists."""
    nt = true_index(rec, n)
    q = min([q for q in rec["q"] if "second" in q], key=lambda q: abs(q["pps"]["edge_sample"] - nt))
    fs = rec["rate_hz"] / q["rate"]["r"]
    dt = q["second"]["edge_at"] + (nt - q["n_edge"]) / fs; w = int(np.floor(dt)); return q["second"]["phc_s"] + w, dt - w


def fine_time_source(rec, n):
    """Which fine time a mark at RECORDED sample n carries: 'anchor' (inside a Q), 'comb_at_X' (the X's own comb), 'bridge'
    (no usable comb at that X: the Hermite bridge), or 'count' (no bridge: the straight count).  For the arms' mark records."""
    seg = _segment_of(rec, n); got = _phi_of(rec, true_index(rec, n), seg) if seg is not None else None
    return got[2] if got is not None else "count"


# ------------------------------------------------------------------------------------------------------- selftest
def _sim(fs=6e6, plan=((30.048e6, 1.2), (207.0e6, 0.8), (30.048e6, 1.2)), eps=-3.5e-6, ramp=8e-9, tick_ns=3.2, d=0.9e-6,
         pps_at_s=1.0, drop_at=None, seed=3, phc0_ns=1_234_567_891_000_000_000, x_comb_amp=0.25, x_wobble_ns=0.0, x_drifter_ns=0.0, x_drifter_amp=0.25, start_transient=None, q_raster=None,
         fmt="INT16_IQ", host="TimeHat", xfer=65536, pps_sym=False, pps_amps=None, pps_late=None, slip=None, calls=None, calls_field=False,
         direct=0):
    """A physically simulated stream: comb edges on the tick grid, a PPS square's edges at every whole and half PHC
    second (the comb edge at the whole second coincides with the PPS edge: one clock), band-limited, the receiver's rate
    (1+eps) wandering by `ramp`/s, a band delay at 207 MHz of -3.9 ns, Gaussian noise, and a transfer log with latency.
    Sample n's PHC time (truth): t(n) = n/fs/(1+eps) + 0.5*ramp*(n/fs)^2 + t_rx0.
    2026-12-20: fmt "U8_IQ" writes librtlsdr's u8 ((v - 127.5) / 127.5, peak 0.6 of full scale); host names the PPS_EDGE_SEP_S entry;
    xfer is the transfer size the PHC reads are logged at; pps_sym gives the half-second edge the comb's sign there (the two edges then
    fold EQUAL, as a high-pass tap's spikes or NewHat's L leg do: by default the falling edge cancels the coincident comb edge);
    pps_amps {segment: (whole, half)} sets the two edges' amplitudes per Q; pps_late (s, amp) adds an edge-like structure that late
    after every whole second, which is 2,016 cells exactly at 31.5 ms.
    The RTL retune slip (U8_IQ only): `slip` samples (default RTL_RETUNE_SLIP) are LOST 100 samples into each segment after the
    first, per retune; `calls` (default 0 then 1 per segment) is how many retunes precede each segment, recorded the live way
    (call_count, phc_call_ns) and, with calls_field, also as 'retune_calls'.  drop_at adds one loss of its own on top."""
    rng = np.random.default_rng(seed); parts = []; segs = []; s = 0; t_rx0 = 0.3217
    xs = []; s_ = 0                                                       # the excursions' sample spans, for the wobble
    for fc, secs in plan:
        if fc > 1e8: xs.append((s_, s_ + int(secs * fs)))
        s_ += int(secs * fs)
    def wobble(n):
        """A clock-phase wander of x_wobble_ns inside each excursion, a half sine that is ZERO at both ends, so the anchors
        never see it and only the comb at X can: the bridge is then wrong by up to x_wobble_ns mid-excursion."""
        scalar = np.ndim(n) == 0; n = np.atleast_1d(np.asarray(n, float)); w = np.zeros_like(n)
        for a_, b_ in xs:
            m = (n >= a_) & (n < b_); w[m] = x_wobble_ns * 1e-9 * np.sin(np.pi * (n[m] - a_) / (b_ - a_))
        return float(w[0]) if scalar else w
    def transient(n):
        """A stream-start RATE transient A ppb decaying with tau s (the Mini's ramp inside Q0): its phase is A*tau*(1 - exp(-t/tau)),
        which no trapezoid between anchors integrates exactly, so gap 1's closure carries the error."""
        if not start_transient: return 0.0
        A, tau = start_transient; t = np.asarray(n, float) / fs
        return A * 1e-9 * tau * (1.0 - np.exp(-t / tau))
    def t_true(n): return n / fs / (1 + eps) + 0.5 * ramp * (n / fs) ** 2 + t_rx0 + wobble(n) + transient(n)
    for i, (fc, secs) in enumerate(plan):
        n = int(secs * fs); H = 48; B = 0.43 * fs; half = H / fs      # the front end passes 86 % of the band at any rate
        tn = t_true(np.arange(s - H, s + n + H))                        # PHC time of each sample
        dd = d + (-3.9e-9 if fc > 1e8 else 0.0)
        k0 = int(np.floor((tn[0] - dd) / 15.625e-6)) - 1; k1 = int(np.ceil((tn[-1] - dd) / 15.625e-6)) + 1
        k = np.arange(k0, k1); te = np.floor(k * 15625.0 / tick_ns) * tick_ns * 1e-9 + dd       # comb edges (PHC s), truncated
        sg = np.where(k % 2 == 0, 1.0, -1.0); amp = np.ones(k.size) * (1.0 if fc < 1e8 else x_comb_amp)   # X: the comb 12 dB down, as at 207 MHz on calretune6; 0 = no comb at X
        # the PPS: edges at whole (+) and half (-) seconds, 6 dB stronger than a comb edge at Q
        kp = np.arange(int(np.floor(tn[0] / 0.5)) - 1, int(np.ceil(tn[-1] / 0.5)) + 1)
        aw, ah = (pps_amps or {}).get(i, (2.0, 2.0)); aw, ah = (aw, ah) if fc < 1e8 else (0.0, 0.0)
        te = np.r_[te, kp * 0.5 + dd]; sg = np.r_[sg, np.where(kp % 2 == 0, 1.0, 1.0 if pps_sym else -1.0)]; amp = np.r_[amp, np.where(kp % 2 == 0, aw, ah)]
        if pps_late and fc < 1e8:
            kl = np.arange(int(np.floor(tn[0])) - 1, int(np.ceil(tn[-1])) + 1)
            te = np.r_[te, kl + pps_late[0] + dd]; sg = np.r_[sg, np.ones(kl.size)]; amp = np.r_[amp, np.full(kl.size, float(pps_late[1]))]
        y = np.zeros(n, np.complex128); lo = 0.3 + 0.001 * i
        def add_edges(te_, sg_, amp_, fcar):
            # sample index of each edge: invert t_true locally (linear in the segment); band-limited edge shape
            ne = np.interp(te_, tn, np.arange(s - H, s + n + H)); c = np.round(ne).astype(np.int64)
            ph = sg_ * amp_ * np.exp(-2j * np.pi * (fcar * te_) + 1j * lo)
            for o in range(-H, H + 1):
                si = c + o; ok = (si >= s) & (si < s + n); tau = (si[ok] - ne[ok]) / fs
                h = 2 * B / fs * np.sinc(2 * B * tau) * (0.5 + 0.5 * np.cos(np.pi * tau / half))
                np.add.at(y, si[ok] - s, ph[ok] * h)
        add_edges(te, sg, amp, fc * (1 + 2e-7))
        if fc > 1e8 and x_drifter_ns:
            # a DRIFTING edge-like family (the +8,774 Hz family of 105.5 MHz on 16:20Z): the comb's own edge train at the comb's level,
            # 12,815 Hz up in carrier (its lines land at -16,960 Hz on the fold), sliding x_drifter_ns in time across the excursion
            kc = k.size; tslide = x_drifter_ns * 1e-9 * np.clip((te[:kc] - tn[0]) / (tn[-1] - tn[0]), 0, 1)
            add_edges(te[:kc] + tslide, sg[:kc], np.full(kc, x_drifter_amp), fc * (1 + 2e-7) + 12815.0)
        y *= 3000.0; y += 400.0 * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
        if fc > 1e8:   # a strong broadcast-like family of unrelated lines, to tempt a power-ranked family choice
            ph0 = np.exp(2j * np.pi * rng.random()); CH = 1 << 22            # chunked: the broadcast form was 13 x n complex128 at once
            for c0 in range(0, n, CH):
                tt = np.arange(s + c0, s + min(c0 + CH, n)) / fs
                for m in range(-6, 7): y[c0:c0 + tt.size] += 2500.0 * ph0 * np.exp(2j * np.pi * (-28627.0 + 64000.0 * m) * tt)
        if fc < 1e8 and q_raster:
            # an INDEPENDENT CW raster in the anchor band (spacing, offset, amplitude): the 40 kHz raster of FoB0, 2026-12-18.  Built on the
            # FFT grid (lines to 1 Hz), one transform pair instead of hundreds of complex exponentials over the segment
            S, c, A = q_raster; fl = np.arange(-int(0.45 * fs // S) * S + c, 0.45 * fs, S); ph0 = np.exp(2j * np.pi * rng.random())
            Y = np.fft.fft(y); Y[np.round(fl * n / fs).astype(np.int64) % n] += A * n * ph0; y = np.fft.ifft(Y)
        parts.append(y); segs.append({"i": i, "role": "Q" if fc < 1e8 else "X", "fc_hz": fc, "start": s, "end": s + n, "lna": 11, "mixer": 8, "vga": 5}); s += n
    x = np.concatenate(parts)
    u8 = fmt == "U8_IQ"; slip = (RTL_RETUNE_SLIP if u8 else 0) if slip is None else int(slip)
    calls = list(calls) if calls is not None else [0] + [1] * (len(segs) - 1)
    drops = ([tuple(drop_at)] if drop_at is not None else []) + [(g["start"] + 100, slip * c) for g, c in zip(segs, calls) if slip * c]
    drops.sort()
    for p0_, n_ in sorted(drops, reverse=True):                       # TRUE-frame positions, removed last first so each stays valid
        x = np.r_[x[:p0_], x[p0_ + n_:]]                              # samples LOST, count continues
        for g in segs:                                                # the worker records boundaries in the RECORDED frame
            for key in ("start", "end"):
                if g[key] > p0_: g[key] = max(p0_, g[key] - n_)
    rdrops = [(p0_ - sum(n2 for p2, n2 in drops if p2 < p0_), n_) for p0_, n_ in drops]   # each loss's RECORDED position
    if u8:
        for g, c in zip(segs, calls):
            g.update(call_count=(0 if c == 0 else max(0, g["start"] - 1000)), phc_call_ns=(None if c == 0 else phc0_ns + 1), gain_db=15.7)
            if calls_field: g["retune_calls"] = c
    cnt = np.arange(xfer, x.size + 1, xfer); lat = rng.uniform(1e6, 4e6, cnt.size)
    # the PHC reads: truth of the LAST sample delivered (+ latency); a lost block makes later reads later for the count
    lost_before = lambda c: sum(n_ for r_, n_ in rdrops if c > r_)
    phc = [int(phc0_ns + t_true(c + lost_before(c)) * 1e9 + l) for c, l in zip(cnt, lat)]
    if fmt == "U8_IQ":
        k_ = 0.6 * 127.5 / max(np.abs(x.real).max(), np.abs(x.imag).max())
        xi = np.empty(2 * x.size, np.uint8); xi[0::2] = np.clip(np.round(x.real * k_ + 127.5), 0, 255); xi[1::2] = np.clip(np.round(x.imag * k_ + 127.5), 0, 255)
    else:
        xi = np.empty(2 * x.size, np.int16); xi[0::2] = np.clip(np.round(x.real), -32768, 32767); xi[1::2] = np.clip(np.round(x.imag), -32768, 32767)
    side = {"capture_id": "simcap", "device": ("rtl-SIM" if fmt == "U8_IQ" else "airspy-2E9C7DD7"), "rate_hz": fs, "segments": segs,
            **({"direct": direct} if u8 and direct is not None else {}),
            "sample_type": fmt, "host": host, "transfer_expected": xfer,
            "transfers": {"count_after": cnt.tolist(), "phc_ns": phc, "dropped_samples": [0] * cnt.size, "sample_count": [xfer] * cnt.size},
            "transport": {"verdict": "PASS", "test1_counts": {"pass": True}, "test2_count_vs_phc": {"pass": True}}}
    def truth(n):
        """(whole PHC seconds as an int, fraction) of sample n IN THE INJECTION-POINT FRAME: the ADC saw the sample d later
        than a signal at the injector would be timed, and the watermark removes exactly that d (it is common to comb, PPS and
        signal after the injection point).  Never one float at 1.2e9 s (238 ns resolution)."""
        f = (phc0_ns % 10 ** 9) / 1e9 + t_true(n + lost_before(n)) - d; w = int(np.floor(f)); return phc0_ns // 10 ** 9 + w, f - w
    return xi, side, truth


def _selftest(quick=False):
    """quick: the clean stream and the 1,000-sample loss only (about 1 min); the full run (about 3 min) is the merge gate."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        # 1. clean: PASS; the comb proved on both Q; t_of recovers the truth to a few ns; comb-at-X finds the coherent family
        xi, side, truth = _sim(); p = os.path.join(td, "sim.cs16"); xi.tofile(p); mm = np.memmap(p, dtype=np.int16, mode="r")
        r = solve(mm, side)
        assert r["verdict"] == "PASS", r["why"]
        assert all(q["proof"]["present"] for q in r["q"]) and all(q["proof"]["db"][64000] > q["proof"]["db"][16000] for q in r["q"])
        errs = []
        for n in (4_000_000, 7_300_000, 17_000_000):
            w, f = t_of(r, n); wt, ft = truth(n); errs.append((w - wt) * 1e9 + (f - ft) * 1e9)
        assert max(abs(e) for e in errs) < 10.0, errs
        xq = r["x"][0]; assert xq["comb_at_x"]["present"] and xq["band_delay"]["source"] == "comb_at_X", xq["comb_at_x"]
        pw = max(xq["families"], key=lambda f: f["power_db"]); assert pw["coh"] < COH_MIN and abs(pw["off_hz"] + 28627) < 300, pw
        # comb-at-X must read the INJECTED band delay (-3.9 ns at 207 MHz in _sim) within its own sd of the mean
        fb = [f for f in xq["families"] if f["off_hz"] == xq["comb_at_x"]["family_off_hz"]][0]
        tol = max(1.5, 3 * fb["sd_ns"] / np.sqrt(fb["n"]))
        assert abs(xq["comb_at_x"]["D_ns"] - (-3.9)) < tol, (xq["comb_at_x"], tol)
        assert r["tests"]["3_pps_vs_comb"]["pass"] and r["tests"]["4_closure"]["pass"]            # two Q: ONE gap, tested (since 12-18)
        assert r["tests"]["4_closure"]["pairs"][0]["tol_ns"] == CLOSURE_INT_TOL_NS and r["x"][0]["fine_time"]["source"] == "comb_at_X", r["tests"]["4_closure"]
        # ---- rate_at (2026-12-20): the receiver-vs-PHC rate across a segment from the fine-time model, against truth's mean rate
        #      there, with _sim's rate ramping 8 ppb/s.  It must hold to 1 ppb on the excursion and on an anchor; the nearest
        #      anchor's comb_rate (that anchor's first 0.35 s, what the arms used until this date) FIRES: off by the ramp x the delay
        def _rate_true_r(n1, n2):                       # truth's mean r over [n1, n2]: PHC seconds per sample x rate_hz
            (w1, f1), (w2, f2) = truth(n1), truth(n2); return ((w2 - w1) + (f2 - f1)) * side["rate_hz"] / (n2 - n1)
        ra_err = {}
        for g_ in side["segments"]:
            a_, b_ = g_["start"] + int(SETTLE_S * side["rate_hz"]), g_["end"]
            ra_err[g_["i"]] = (rate_at(r, a_, b_)["r"] - _rate_true_r(a_, b_)) * 1e9
        xg_ = side["segments"][1]; a_, b_ = xg_["start"] + int(SETTLE_S * side["rate_hz"]), xg_["end"]
        q0_ = r["q"][0]; cr_err = (q0_["rate"]["r"] - _rate_true_r(a_, b_)) * 1e9
        # MEASURED on this sim (12-20): anchors 0.6 ppb, the excursion's own comb 1.8-3.9 ppb (at -3.5/-55.7 ppm, +8/-20 ppb/s);
        # the nearest anchor's comb_rate missed the excursion by -8.9 to +27.4 ppb.  Bounds: anchors 1.5, excursion 5, and the
        # old rate must miss by more than twice what rate_at does there (the firing half)
        xi_ = xg_["i"]
        assert max(abs(v) for k_, v in ra_err.items() if k_ != xi_) < 1.5 and abs(ra_err[xi_]) < 5.0, ra_err
        assert abs(cr_err) > max(5.0, 2 * abs(ra_err[xi_])), (ra_err, cr_err)
        assert rate_at(r, (a_ + b_) // 2)["source"] == "comb_at_X"
        ra_note = (f"rate_at within {max(abs(v) for k_, v in ra_err.items() if k_ != xi_):.2f} ppb of truth's mean rate on the anchors and "
                   f"{ra_err[xi_]:+.2f} on the excursion (the nearest anchor's comb_rate, read from its first 0.35 s, misses the "
                   f"excursion's by {cr_err:+.1f} ppb under the 8 ppb/s ramp: FIRES)")
        # ---- the X's OWN comb as fine time (Bob's go, 12-18): a 40 ns half-sine clock wander inside a 3 s excursion, zero at both
        #      ends so no anchor sees it; the bridge (and the old straight count) are wrong by 40 ns mid-excursion, the comb at X right
        xw, sidew, truthw = _sim(plan=((30.048e6, 1.2), (207.0e6, 3.0), (30.048e6, 1.2)), x_wobble_ns=40.0); pw_ = os.path.join(td, "wob.cs16"); xw.tofile(pw_)
        rw = solve(np.memmap(pw_, dtype=np.int16, mode="r"), sidew); ftw = rw["x"][0]["fine_time"]
        assert rw["verdict"] == "PASS" and ftw["source"] == "comb_at_X", (rw["why"], ftw.get("why"))
        xs0 = sidew["segments"][1]["start"]; nsw = [int(xs0 + fr_ * 3.0 * 6e6) for fr_ in (0.25, 0.5, 0.75)]
        # truth for a SIGNAL in the X band: _sim's truth is the injection-point time through the Q band; the X band is 3.9 ns
        # earlier (its injected band delay), so a sample in X holds injector time 3.9 ns later.  With the X's own comb as fine
        # time that band delay is common to comb and signal and cancels, which is why band_delay reads 0.0 for comb_at_X
        tx = lambda n: (truthw(n)[0], truthw(n)[1] + 3.9e-9)
        e_new = [((t_of(rw, n)[0] - tx(n)[0]) + (t_of(rw, n)[1] - tx(n)[1])) * 1e9 for n in nsw]
        e_old = [((t_of_count(rw, n)[0] - tx(n)[0]) + (t_of_count(rw, n)[1] - tx(n)[1])) * 1e9 for n in nsw]
        assert max(abs(e) for e in e_new) < 4.0 and abs(e_old[1]) > 25.0, (e_new, e_old)
        # D = comb minus bridge in Phi (T = t - Phi): a later PHC time for the same sample is a SMALLER Phi, so the +40 ns wobble
        # reads negative, its median about -0.7 x 40 plus the -3.9 ns band delay
        assert -45.0 < ftw["D_median_ns"] < -20.0 and ftw["pp_ns"] > 25.0 and fine_time_source(rw, nsw[1]) == "comb_at_X", {k: ftw[k] for k in ("D_median_ns", "pp_ns", "rms_ns", "deg")}
        # ---- a DRIFTING coherent family at the X (the +8,774 Hz family on 105.5 MHz, 12-18): coherent over a second, its time
        #      sliding 1.5 us across the excursion. The pre-pass scores the first AND last second: the drift excludes it from the
        #      ambiguity candidates. A first-second-only score (the pre-pass's first version) would have admitted it (sd_first under
        #      200 ns) and refused the excursion as ambiguous; this case fires on that predicate
        xd, sided, truthd = _sim(plan=((30.048e6, 1.2), (207.0e6, 3.0), (30.048e6, 1.2)), x_drifter_ns=1500.0); pd_ = os.path.join(td, "drift.cs16"); xd.tofile(pd_)
        rd = solve(np.memmap(pd_, dtype=np.int16, mode="r"), sided); xdr = rd["x"][0]; fd = [f for f in xdr["families"] if abs(f["off_hz"] + 16960.0) < 400]
        assert rd["verdict"] == "PASS" and xdr["fine_time"]["source"] == "comb_at_X" and not xdr["family_pick"]["ambiguous"], (rd["why"], xdr["fine_time"].get("why"), xdr["family_pick"])
        assert fd and fd[0]["coh"] >= COH_MIN and abs(fd[0]["D_drift_ns"]) > 500 and fd[0]["sd_ns"] > 4 * X_FIT_RMS_MAX_NS, fd
        assert fd[0]["sd_first_ns"] < 4 * X_FIT_RMS_MAX_NS, fd                    # the one-second score alone WOULD have admitted it
        assert all(abs(c["off_hz"] + 16960.0) > 400 for c in xdr["family_pick"]["candidates"]), xdr["family_pick"]
        e_d = [((t_of(rd, n)[0] - truthd(n)[0]) + (t_of(rd, n)[1] - truthd(n)[1] - 3.9e-9)) * 1e9 for n in nsw]
        assert max(abs(e) for e in e_d) < 4.0, e_d
        # ---- LOCATION under a ramping first anchor (TimeHat 18:45Z: "closes to 109 ns, next 5,931", refused on the old 100 ns bound):
        #      a 250 ppb stream-start transient (tau 3 s) puts over 100 ns into gap 1's trapezoid closure; one block lost at the
        #      first retune. The old score (max of D and closure) refused it on the closure floor; the score on comb-at-X D locates it
        xl, sidel, _ = _sim(plan=((30.048e6, 1.2), (207.0e6, 6.0), (30.048e6, 1.2)), start_transient=(250.0, 3.0),
                            drop_at=(int(1.2 * 6e6) + 50, RETUNE_QUANTUM)); pl_ = os.path.join(td, "loc.cs16"); xl.tofile(pl_)
        rl = solve(np.memmap(pl_, dtype=np.int16, mode="r"), sidel); rlc = rl["retune_loss"]["candidates"]
        win = min(rlc, key=lambda c: c["score_ns"] if c["score_ns"] is not None else 1e9)
        rcx = rl["x"][0]["retune_correction"]
        assert rl["verdict"] == "PASS" and rcx["method"] == "count" and rcx["samples"] == RETUNE_QUANTUM and win["lost_at"] == {"0": 1, "1": 0}, (rl["why"], rcx, rlc)
        assert win["score_ns"] < LOCATE_TOL_NS and win["closure_ns"] > 100.0, win      # D locates it; the closure floor (old score) would not
        assert rl["tests"]["4_closure"]["pass"] and abs(rl["tests"]["4_closure"]["pairs"][0]["closure_ns"]) > 100.0, rl["tests"]["4_closure"]
        # ---- the mirror: NO comb at X -> the fine time rides the bridge, the record says so, the band delay is the carried bound
        xn, siden, truthn = _sim(plan=((30.048e6, 1.2), (207.0e6, 3.0), (30.048e6, 1.2)), x_comb_amp=0.0); pn_ = os.path.join(td, "nocomb.cs16"); xn.tofile(pn_)
        rn = solve(np.memmap(pn_, dtype=np.int16, mode="r"), siden); ftn = rn["x"][0]["fine_time"]
        assert rn["verdict"] == "PASS" and ftn["source"] == "bridge" and ftn["why"], (rn["why"], ftn)
        # on the bridge the X band's delay is NOT common to comb and signal: the carried calibration applies (the sim's device has one
        # at 207 MHz), else the 50 ns assumed0 bound
        assert rn["x"][0]["band_delay"]["source"] == "cal" and rn["x"][0]["band_delay"]["ns"] == -3.9 and fine_time_source(rn, nsw[1]) == "bridge", rn["x"][0]["band_delay"]
        # a cal is a value AT A CONFIGURATION: the same capture with the excursion at other gains gets assumed0, the mismatch named
        siden["segments"][1]["lna"] = 14; rg = solve(np.memmap(pn_, dtype=np.int16, mode="r"), siden); bdg = rg["x"][0]["band_delay"]
        assert bdg["source"] == "assumed0" and "mini207-1218" in bdg.get("cal_not_applied", "") and bdg["sd_ns"] == 50.0, bdg
        assert cal_applies({"gains": {"lna": 11}}, {"lna": 11, "vga": 5}) and not cal_applies({"gains": {"lna": 11}}, {"lna": 14}) and not cal_applies({}, {"lna": 11})
        assert rn["tests"]["4_closure"]["pairs"][0]["tol_ns"] == CLOSURE_TOL_NS and rn["tests"]["4_closure"]["pass"], rn["tests"]["4_closure"]
        e_br = [((t_of(rn, n)[0] - truthn(n)[0]) + (t_of(rn, n)[1] - truthn(n)[1])) * 1e9 for n in nsw]
        assert max(abs(e) for e in e_br) < 8.0, e_br                                  # a smooth clock: the bridge is right to a few ns
        d_sim = xq["comb_at_x"]["D_ns"]
        # 2. a 1,000-sample loss inside the excursion: test 3 FAILS (the PPS interval is short of the comb's prediction)
        # a drop INSIDE an anchor (the 16:00Z TimeHat capture: 1.44 M samples reported dropped inside Q3) is refused BY NAME
        xia, sidea, _ = _sim(drop_at=(side["segments"][2]["start"] + 3_000_000, 100_000)); pa_ = os.path.join(td, "anchor.cs16"); xia.tofile(pa_)
        ra_ = solve(np.memmap(pa_, dtype=np.int16, mode="r"), sidea)
        assert ra_["verdict"] == "FAIL" and any(w.startswith("Q2: anchor fit rms") for w in ra_["why"]), ra_["why"]
        rms_by_i = {q["i"]: q["anchor"]["rms_ns"] for q in ra_["q"]}
        assert rms_by_i[2] > ANCHOR_RMS_MAX_NS and rms_by_i[0] < ANCHOR_RMS_MAX_NS, rms_by_i
        xi2, side2, _ = _sim(drop_at=(9_500_000, 1000)); p2 = os.path.join(td, "drop.cs16"); xi2.tofile(p2)
        r2 = solve(np.memmap(p2, dtype=np.int16, mode="r"), side2)
        g3 = r2["tests"]["3_pps_vs_comb"]["pairs"][0]
        assert r2["verdict"] == "FAIL" and not g3["pass"] and abs(g3["gap_samples"] + 1000) < 5, g3
        rl_ok = True
        if quick:
            print(f"wms selftest --quick OK -- clean PASS, t_of within {max(abs(e) for e in errs):.1f} ns, band delay {d_sim:+.1f} ns "
                  f"(injected -3.9, tol {tol:.1f}); a 1,000-sample loss FAILS test 3 ({g3['gap_samples']:+.0f} samples); test 4 and the "
                  "transport-FAIL case are in the full run"); return
        # 2b. RETUNE LOSSES of exactly one quantum (8192): at retune 1 (the X segment's first samples) and at retune 2 (Q-after's
        #     first samples): each is LOCATED by comb-at-X, the record says method count with the right retune, t_of stays within
        #     10 ns of truth, the verdict is PASS and the sidecar's transport FAIL is explained; two quanta at retune 1 likewise
        for where, lost_at, nblk in ((side["segments"][1]["start"] + 100, {"0": 1, "1": 0}, 1), (side["segments"][2]["start"] + 100, {"0": 0, "1": 1}, 1),
                                     (side["segments"][1]["start"] + 100, {"0": 2, "1": 0}, 2)):
            xiq, sideq, truthq = _sim(drop_at=(where, nblk * RETUNE_QUANTUM)); pq = os.path.join(td, "rl.cs16"); xiq.tofile(pq)
            steps_logged = [{"from": 0, "to": 1, "step_samples": 8200.0 if lost_at["0"] else 30.0}, {"from": 1, "to": 2, "step_samples": 8200.0 * nblk if lost_at["1"] else (8200.0 * (nblk - 1) + 20.0 if nblk > 1 else 20.0)}]
            if lost_at["0"] and nblk > 1: steps_logged[0]["step_samples"] = 8200.0 * nblk; steps_logged[1]["step_samples"] = 20.0
            sideq["transport"] = {"verdict": "FAIL", "why": ["count vs PHC: a 8200-sample step"], "test1_counts": {"pass": True},
                                  "test2_count_vs_phc": {"pass": False, "steps": steps_logged, "floor_noise_samples": 20.0}}
            rq = solve(np.memmap(pq, dtype=np.int16, mode="r"), sideq); rc = rq["x"][0].get("retune_correction")
            assert rq["verdict"] == "PASS", (lost_at, rq["why"])
            assert rc["method"] == "count" and rc["lost_at"] == lost_at and rc["discriminator"] == "comb_at_X" and abs(rc["closure_ns"]) < 50, rc
            assert rq["x"][0]["offset_samples"] == (nblk * RETUNE_QUANTUM if lost_at["0"] else 0) and "transport_explained" in rq
            e = []
            for n in (4_000_000, 7_300_000, 17_000_000):
                w, f = t_of(rq, n); wt, ft = truthq(n); e.append((w - wt) * 1e9 + (f - ft) * 1e9)
            assert max(abs(v) for v in e) < 10.0, (lost_at, e)
        # 2c. LOCATION FROM ONE BUILD (2026-12-20, MadHat's 20:10Z R2 capture: [18, 2] blocks, 57 builds, 14 min).
        #     (i) the analytic score of EVERY assignment agrees with that assignment's own full build (LOCATE_VERIFY_ALL), at
        #     6 and 10 MS/s, and the loss is still located and corrected; the 2-block rival sits where the cell arithmetic puts
        #     it (8192 x 2 / 10 MS/s mod 15.625 us = 2,225 ns from whole; 1 block = 6,700 ns)
        global LOCATE_VERIFY_ALL
        edge_note = []
        for fs_, nblk, at, la in ((6e6, 2, 1, {"0": 2, "1": 0}), (10e6, 2, 2, {"0": 0, "1": 2})):
            _, s0_, _ = _sim(fs=fs_)
            xiq, sideq, truthq = _sim(fs=fs_, drop_at=(s0_["segments"][at]["start"] + 100, nblk * RETUNE_QUANTUM)); pq = os.path.join(td, "rl_fast.cs16"); xiq.tofile(pq)
            sideq["transport"] = {"verdict": "FAIL", "why": ["count vs PHC: a step"], "test1_counts": {"pass": True},
                                  "test2_count_vs_phc": {"pass": False, "floor_noise_samples": 20.0, "steps": [
                                      {"from": 0, "to": 1, "step_samples": 8200.0 * nblk if la["0"] else 30.0},
                                      {"from": 1, "to": 2, "step_samples": 8200.0 * nblk if la["1"] else 20.0}]}}
            LOCATE_VERIFY_ALL = True
            try: rq = solve(np.memmap(pq, dtype=np.int16, mode="r"), sideq)
            finally: LOCATE_VERIFY_ALL = False
            rl_ = rq["retune_loss"]; cs_ = rl_["candidates"]
            assert rq["verdict"] == "PASS" and rq["x"][0]["retune_correction"]["lost_at"] == la, (fs_, rq["why"])
            assert all(c["score_built_ns"] is not None and abs(c["score_ns"] - c["score_built_ns"]) < 25.0 for c in cs_), (fs_, cs_)
            cell_ns = CELL * 1e9; pred = {k: min((k * RETUNE_QUANTUM / fs_ * 1e9) % cell_ns, cell_ns - (k * RETUNE_QUANTUM / fs_ * 1e9) % cell_ns) for k in (1, 2)}
            for c in cs_:
                k = abs(int(c["lost_at"]["0"]) - int(la["0"]))
                if k: assert abs(c["score_ns"] - pred[k]) < 60.0, (fs_, c, pred)
            e = []
            for n in (int(0.4 * fs_), int(1.6 * fs_), int(2.6 * fs_)):
                w, f = t_of(rq, n); wt, ft = truthq(n); e.append((w - wt) * 1e9 + (f - ft) * 1e9)
            assert max(abs(v) for v in e) < 10.0, (fs_, e)
            # (iii) THE EDGES FIRE (the lead's review, 12-20): set a bound BETWEEN a candidate's analytic and built scores, so a
            #       decision on the analytic score and one on the built score (the old loop's rule) come out different, and require
            #       LOCATE_EDGE_BUILD to give the BUILT one.  6 MS/s: the WINNER's edge, LOCATE_TOL between its scores (the winner is
            #       not the base build: analytic 10.5, built 1.1 ns); without the edge build the analytic gate refuses a capture the
            #       old loop accepts.  10 MS/s: the RIVAL's edge, LOCATE_MARGIN between the runner-up's scores (analytic 2,228.8,
            #       built 2,223.2 ns), the dangerous direction: without the edge build an unbuilt rival lets through an acceptance
            #       the old loop refuses
            winc = min(cs_, key=lambda c: c["score_built_ns"])
            if fs_ == 6e6:
                a_, b_ = winc["score_ns"], winc["score_built_ns"]; name = "LOCATE_TOL_NS"; mid = 0.5 * (a_ + b_)
                want = {True: b_ <= mid, False: False}
            else:
                riv = min((c for c in cs_ if c is not winc), key=lambda c: c["score_built_ns"])
                a_, b_ = riv["score_ns"], riv["score_built_ns"]; name = "LOCATE_MARGIN_NS"; mid = 0.5 * (a_ + b_)
                want = {True: b_ >= mid, False: a_ >= mid}
            assert want[True] != want[False], (fs_, name, a_, b_)          # the bound must separate the two rules, or nothing is shown
            g_ = globals(); saved_b = g_[name]
            try:
                g_[name] = mid
                for edge in (True, False):
                    g_["LOCATE_EDGE_BUILD"] = edge
                    re_ = solve(np.memmap(pq, dtype=np.int16, mode="r"), sideq)
                    assert (re_["verdict"] == "PASS") == want[edge], (fs_, name, mid, edge, a_, b_, re_["why"])
            finally:
                g_[name] = saved_b; g_["LOCATE_EDGE_BUILD"] = True
            edge_note.append(f"{name} at {mid:.1f} ns between analytic {a_:.1f} and built {b_:.1f} ({fs_ / 1e6:g} MS/s): "
                             f"{'PASS' if want[True] else 'FAIL'} on the built score, {'PASS' if want[False] else 'FAIL'} without the edge build")
        # (ii) BY CONSTRUCTION: the boundary is predicted, not tuned.  With d the smallest block shift inside
        #      LOCATE_MARGIN - LOCATE_TOL of a whole cell, assignment m of k blocks around one excursion has a rival iff m >= d or
        #      m <= k - d, so EVERY assignment has one iff k >= 2d - 1.  d is computed here from the cell arithmetic alone, not by
        #      locate_ambiguous: at 10 MS/s d = 7 (367.0016 cells, 25 ns), so 13 is ambiguous and 12 is not; at 6 MS/s d = 5
        #      (436.9067 cells, 1,458 ns), so 9 is and 8 is not.  Both sides of each boundary
        segs3 = [{"i": 0}, {"i": 1}, {"i": 2}]; lim_ = LOCATE_MARGIN_NS - LOCATE_TOL_NS
        for fs_, d_want in ((10e6, 7), (6e6, 5)):
            d_ = next(k for k in range(1, 200) if abs(_wrap_cell_ns(k * RETUNE_QUANTUM / fs_ * 1e9)) < lim_); assert d_ == d_want, (fs_, d_)
            lo, hi = 2 * d_ - 2, 2 * d_ - 1
            pp = lambda k: [[dict(zip([0, 1], c)) for c in _compositions(k, 2)]]
            assert locate_ambiguous(pp(lo), segs3, [1], fs_, RETUNE_QUANTUM) is None, (fs_, lo)
            amb_ = locate_ambiguous(pp(hi), segs3, [1], fs_, RETUNE_QUANTUM); assert amb_ is not None and amb_["pair"] == 0, (fs_, hi)
        assert locate_ambiguous([[dict(zip([0, 1], c)) for c in _compositions(2, 2)]], segs3, [1], 10e6, RETUNE_QUANTUM) is None
        #      ... and end to end: the 20:10Z case (18 blocks at the first retune, 10 MS/s) is REFUSED with the reason and NO location
        #      build; the old loop built 19 times here and refused on "D 17 vs 21 ns"
        _, s0_, _ = _sim(fs=10e6)
        xiq, sideq, _ = _sim(fs=10e6, drop_at=(s0_["segments"][1]["start"] + 100, 18 * RETUNE_QUANTUM)); pq = os.path.join(td, "rl_18.cs16"); xiq.tofile(pq)
        sideq["transport"] = {"verdict": "FAIL", "why": ["count vs PHC: a step"], "test1_counts": {"pass": True},
                              "test2_count_vs_phc": {"pass": False, "floor_noise_samples": 20.0, "steps": [{"from": 0, "to": 1, "step_samples": 8200.0 * 18},
                                                                                                           {"from": 1, "to": 2, "step_samples": 20.0}]}}
        rq = solve(np.memmap(pq, dtype=np.int16, mode="r"), sideq); rl_ = rq["retune_loss"]
        assert rq["verdict"] == "FAIL" and rl_["builds"] == 0 and rl_["by_construction"]["pair"] == 0, (rq["why"], rl_.get("builds"))
        assert any("by construction" in w for w in rq["why"]) and abs(rl_["by_construction"]["example"]["D_diff_ns"][0]) < 30.0, rq["why"]
        # a NON-quantum loss (1,000 samples) stays a FAIL, with its remainder printed
        assert any("NOT a whole number" in w and "remainder" in w for w in r2["why"]), r2["why"]
        # transport_explained is VERIFIED: the same located loss with a sidecar logging a 50,000-sample step is NOT explained -> FAIL
        xiq, sideq, _ = _sim(drop_at=(side["segments"][1]["start"] + 100, RETUNE_QUANTUM)); pq = os.path.join(td, "rl2.cs16"); xiq.tofile(pq)
        sideq["transport"] = {"verdict": "FAIL", "why": ["count vs PHC: a 50000-sample step"], "test1_counts": {"pass": True},
                              "test2_count_vs_phc": {"pass": False, "steps": [{"from": 0, "to": 1, "step_samples": 50000.0}, {"from": 1, "to": 2, "step_samples": 10.0}], "floor_noise_samples": 20.0}}
        rq = solve(np.memmap(pq, dtype=np.int16, mode="r"), sideq)
        assert rq["verdict"] == "PASS" and "transport_explained" in rq and "transport_floor_shift_warning" in rq, (rq["why"], rq.get("transport_floor_shift_warning"))
        assert rq["transport_step_residual_samples"][0]["residual"] == 50000.0 - RETUNE_QUANTUM and rq["transport_step_residual_samples"][0]["covered_by_test3"]
        # a test-2 step with NO loss (test 3 passes): inside the Q bracket it is the floor moving -> explained, PASS (TimeHat 14:55Z)
        sidef = json.loads(json.dumps(side)); sidef["transport"] = {"verdict": "FAIL", "why": ["count vs PHC: a 3519-sample step"], "test1_counts": {"pass": True},
                                                                   "test2_count_vs_phc": {"pass": False, "tol_samples": 1000, "steps": [{"from": 0, "to": 1, "step_samples": 3519.1}, {"from": 1, "to": 2, "step_samples": 242.1}], "floor_noise_samples": 21.0}}
        rf_ = solve(mm, sidef)
        assert rf_["verdict"] == "PASS" and "with NO loss" in rf_["transport_explained"] and "transport_floor_shift_warning" not in rf_, (rf_["why"], rf_.get("transport_explained"))
        assert rf_["transport_step_residual_samples"][0]["residual"] == 3519.1 and rf_["x"][0]["retune_correction"]["method"] == "none"
        # ... the same step logged at a retune OUTSIDE the bracket (trailing X) with no loss: FAIL
        xiq, sideq, _ = _sim(plan=((30.048e6, 1.2), (207.0e6, 0.8), (30.048e6, 1.2), (207.0e6, 0.8))); pq = os.path.join(td, "fs2.cs16"); xiq.tofile(pq)
        sideq["transport"] = {"verdict": "FAIL", "why": ["count vs PHC"], "test1_counts": {"pass": True},
                              "test2_count_vs_phc": {"pass": False, "tol_samples": 1000, "steps": [{"from": 0, "to": 1, "step_samples": 30.0}, {"from": 1, "to": 2, "step_samples": 10.0}, {"from": 2, "to": 3, "step_samples": 3519.0}], "floor_noise_samples": 20.0}}
        rq = solve(np.memmap(pq, dtype=np.int16, mode="r"), sideq)
        assert rq["verdict"] == "FAIL" and any("outside the Q bracket" in w for w in rq["why"]), rq["why"]
        # ... but a logged step at a retune OUTSIDE the Q bracket (a trailing X after the last Q) is covered by no comb test: FAIL
        plan_tail = ((30.048e6, 1.2), (207.0e6, 0.8), (30.048e6, 1.2), (207.0e6, 0.8))
        xiq, sideq, _ = _sim(plan=plan_tail, drop_at=(side["segments"][1]["start"] + 100, RETUNE_QUANTUM)); pq = os.path.join(td, "rl2b.cs16"); xiq.tofile(pq)
        sideq["transport"] = {"verdict": "FAIL", "why": ["count vs PHC"], "test1_counts": {"pass": True},
                              "test2_count_vs_phc": {"pass": False, "steps": [{"from": 0, "to": 1, "step_samples": 8200.0}, {"from": 1, "to": 2, "step_samples": 10.0}, {"from": 2, "to": 3, "step_samples": 8200.0}], "floor_noise_samples": 20.0}}
        rq = solve(np.memmap(pq, dtype=np.int16, mode="r"), sideq)
        assert rq["verdict"] == "FAIL" and "transport_explained" not in rq and any("outside the Q bracket" in w for w in rq["why"]), rq["why"]
        assert not rq["transport_step_residual_samples"][2]["covered_by_test3"]
        # REFUSAL branches (ask which branch has never run): the same loss with NO comb at X and two Q cannot be located
        xiq, sideq, _ = _sim(drop_at=(side["segments"][1]["start"] + 100, RETUNE_QUANTUM), x_comb_amp=0.0); pq = os.path.join(td, "rl3.cs16"); xiq.tofile(pq)
        rq = solve(np.memmap(pq, dtype=np.int16, mode="r"), sideq)
        assert rq["verdict"] == "FAIL" and any("cannot be LOCATED" in w for w in rq["why"]), rq["why"]
        assert not any((x.get("retune_correction") or {}).get("method") == "count" for x in rq["x"]) and not rq["x"][0]["comb_at_x"]["present"]
        # ... and with THREE Q and no comb at X, test 4 checks the total and cannot assign: every candidate scores alike -> refused
        plan5 = ((30.048e6, 1.2), (207.0e6, 0.8), (30.048e6, 1.2), (207.0e6, 0.8), (30.048e6, 1.2))
        xiq, sideq, _ = _sim(plan=plan5, drop_at=(side["segments"][1]["start"] + 100, RETUNE_QUANTUM), x_comb_amp=0.0); pq = os.path.join(td, "rl4.cs16"); xiq.tofile(pq)
        rq = solve(np.memmap(pq, dtype=np.int16, mode="r"), sideq)
        assert rq["verdict"] == "FAIL" and any("cannot be LOCATED" in w and "cannot assign" in w for w in rq["why"]), rq["why"]
        assert not any((x.get("retune_correction") or {}).get("method") == "count" for x in rq["x"])
        # test 4 on EVERY gap (since 12-18 evening): the gap holding the UNLOCATED block (offsets 0) misses by the block's non-integer
        # cell part, 8192 / 6 MS/s = 87.38 cells -> 0.38 x 15.625 us = 5.96 us; the gap without a loss still closes (the loss is real and whole)
        c4 = {tuple(p_["q"]): p_ for p_ in rq["tests"]["4_closure"]["pairs"]}
        assert not c4[(0, 2)]["pass"] and abs(abs(c4[(0, 2)]["closure_ns"]) - 5958.0) < 60.0 and c4[(2, 4)]["pass"], rq["tests"]["4_closure"]
        refusals_ok = True
        # 2c. MEMORY: a production-shaped 10 MS/s capture (MadHat's coldstart item: Q 5 s / X 13 s / Q 5 s, 230 M samples, 920 MB) solved in a CHILD
        #     process must peak under MEM_MAX_MB of RSS, read as VmHWM from /proc/self/status.  NOT ru_maxrss: an exec'd child's
        #     ru_maxrss carries the FORKING parent's high-water mark (exec_mmap records the old mm's hiwater into signal->maxrss),
        #     measured 2026-12-18: parent and child both read 8,739 MB, the parent's sim.  VmHWM is the current mm's own peak.  MadHat (8 GB) went down on 2026-12-18 15:12Z with
        #     two arms each holding a 13 s X as complex128 (2.1 GB) plus copies; this asserts the streaming form, not describes it.
        import subprocess
        xm, sidem, _ = _sim(fs=10e6, plan=((30.048e6, 5.0), (105.5e6, 13.0), (30.048e6, 5.0))); pm = os.path.join(td, "mem.cs16"); xm.tofile(pm)
        del xm; sidem["iq"] = pm; json.dump(sidem, open(os.path.join(td, "mem.json"), "w"))
        child = ("import json, sys, numpy as np, wms; mm, side = wms.load_capture(sys.argv[1], sys.argv[2]); r = wms.solve(mm, side); "
                 "hwm = [int(l.split()[1]) / 1024 for l in open('/proc/self/status') if l.startswith('VmHWM')][0]; "
                 "print(json.dumps({'verdict': r['verdict'], 'why': r['why'][:3], 'maxrss_mb': hwm}))")
        pr_ = subprocess.run([sys.executable, "-c", child, pm, os.path.join(td, "mem.json")], capture_output=True, text=True,
                             cwd=os.path.dirname(os.path.abspath(__file__)), timeout=1200)
        assert pr_.returncode == 0, pr_.stderr[-800:]
        memr = json.loads(pr_.stdout.strip().splitlines()[-1])
        assert memr["verdict"] == "PASS", memr
        assert memr["maxrss_mb"] < MEM_MAX_MB, memr
        mem_mb = memr["maxrss_mb"]
        # 3. three Q and two X: test 4 runs and passes on a clean stream; a loss between the last pair FAILS it
        plan = ((30.048e6, 1.2), (207.0e6, 0.8), (30.048e6, 1.2), (207.0e6, 0.8), (30.048e6, 1.2))
        xi3, side3, truth3 = _sim(plan=plan); p3 = os.path.join(td, "three.cs16"); xi3.tofile(p3)
        r3 = solve(np.memmap(p3, dtype=np.int16, mode="r"), side3)
        assert r3["verdict"] == "PASS" and r3["tests"]["4_closure"]["pass"], (r3["why"], r3["tests"]["4_closure"])
        c4 = r3["tests"]["4_closure"]["triples"][0]["closure_ns"]
        xi4, side4, _ = _sim(plan=plan, drop_at=(21_000_000, 6)); p4 = os.path.join(td, "slip.cs16"); xi4.tofile(p4)
        r4 = solve(np.memmap(p4, dtype=np.int16, mode="r"), side4)
        # 6 samples = 1.0 us lost INSIDE the second X: the X's own fine time breaks (a 1 us step in its comb-minus-bridge series, fit
        # rms far over 50 ns), so that X rides the bridge, the pair's tolerance drops to 50 ns, and the closure catches the slip
        t4 = {tuple(p_["q"]): p_ for p_ in r4["tests"]["4_closure"]["pairs"]}[(2, 4)]; ftx = [x for x in r4["x"] if x["i"] == 3][0]["fine_time"]
        assert ftx["source"] == "bridge" and any("in-X fit" in w for w in ftx["why"]), ftx.get("why")
        assert not t4["pass"] and t4["x_on_bridge"] == [3] and abs(abs(t4["closure_ns"]) - 1000.0) < 100, t4
        # 4. a transport FAIL in the sidecar is a FAIL here whatever the RF says; the exact-fold ratio for the R2's rates
        assert exact_ratio(6e6) == (16, 15) and exact_ratio(10e6) == (28, 25) and exact_ratio(2.5e6) == (32, 25) and exact_ratio(2.048e6) == (1, 1)
        for fs_ in (6e6, 10e6, 2.5e6):
            p_, q_ = exact_ratio(fs_); assert (fs_ * p_ / q_) % LINE_HZ == 0, (fs_, p_, q_)       # BOTH grids fold exactly
        y = resample_rational(np.exp(2j * np.pi * 64000.0 * np.arange(1_000_000) / 10e6).astype(np.complex64), 28, 25)
        assert abs(np.argmax(np.abs(np.fft.fft(y))) * 11.2e6 / y.size - 64000.0) < 10, "a line moved under 28/25 resampling"
        xi6, side6, _ = _sim(fs=10e6, plan=((30.048e6, 1.0),)); x6 = (xi6[0::2].astype(np.float32) + 1j * xi6[1::2].astype(np.float32)).astype(np.complex64)
        pr = comb_proof(lambda i, j: x6[i:j], 2_000_000, x6.size, 10e6)
        assert pr["present"] and 64000 in pr["db"] and 32000 in pr["db"], pr      # the simulated comb proved at the R2's rate
        # 5. THE RIVAL RULE (2026-12-19, the 40 kHz raster of FoB0): +3 dB is judged against CONTAINING grids only; a non-containing
        #    raster is RECORDED, never refused.  ⚠ 2026-12-21 (Caleb, Survey's MadHat BBG2 refusal): "containing" now means 64k/g ODD
        #    (12.8k) or a multiple of 64k, the grids that fill the 64k ON column and not its MID column.  16k fills the mid column too, so
        #    a 16k raster cannot make the 64k score and is recorded; what the 16k rule refused was the comb's own even family.
        #    Fires once on the masquerade it exists for (a 12.8k raster and NO comb: the 64k score passes its floor, the rule refuses) and
        #    passes the compliant cases: a comb with evens 12.5 dB down (Survey's 06:12:25Z split) and half-orders 15 dB down (the
        #    period-2 edge modulation measured at UHF), at two SNRs, where the old rule refused the stronger; a 16k raster beside the
        #    comb; a 40k raster 0.7 dB under it.  ⚠ The simulated comb is flat across the
        #    band, so "score 1 dB under" means per-line parity, which also breaks the PPS slot fold (a 25 us pulse train of the comb's
        #    power); the real raster's lines were 16 dB under the comb's strongest and only its MEDIAN line within 3 dB, so the
        #    solve-level cases use weaker rasters.
        def _qp(S, A):
            xi_, side_, _ = _sim(plan=((30.048e6, 1.0),), q_raster=(S, 5000.0, A)); x_ = (xi_[0::2].astype(np.float32) + 1j * xi_[1::2].astype(np.float32)).astype(np.complex64)
            return comb_proof(lambda i, j: x_[i:j], 1_500_000, x_.size, 6e6)
        def _lines(fams, fs_=6e6, n_=1_500_000, sd=1.0, seed=11):
            """Lines synthesized on exact FFT bins (4 Hz at these defaults): fams = [(spacing_hz, offset_hz, amplitude)], over the
            86 % of the band the simulated front end passes, random phases, complex Gaussian noise of sd per sample."""
            rg = np.random.default_rng(seed); X = np.zeros(n_, np.complex128); df_ = fs_ / n_
            for sp, off, amp in fams:
                f_ = off + sp * np.arange(-int(0.43 * fs_ // sp) - 1, int(0.43 * fs_ // sp) + 2); f_ = f_[np.abs(f_) < 0.43 * fs_]
                X[np.round(f_ / df_).astype(int) % n_] = amp * n_ * np.exp(2j * np.pi * rg.random(f_.size))
            x_ = np.fft.ifft(X) + sd * (rg.standard_normal(n_) + 1j * rg.standard_normal(n_)) / np.sqrt(2)
            return comb_proof(lambda i, j: x_[i:j].astype(np.complex64), 0, n_, fs_)
        old_rule = lambda pr_: pr_["db"][64000] >= PROOF_MIN_DB and all(pr_["db"][64000] > pr_["db"][g_] + 3.0 for g_ in (12800, 16000))
        pm = _lines([(12800.0, 0.0, 0.05)])                               # the masquerade: no comb, a raster on 12.8k
        assert not pm["present"] and pm["db"][64000] >= PROOF_MIN_DB and pm["db"][12800] >= pm["db"][64000] - 3.0 and pm["judged_rivals"] == [12800], pm["db"]   # FIRES
        ev, hv = 10 ** (-12.5 / 20), 10 ** (-15.0 / 20); pe = {}
        for A_ in (0.06, 0.2):                                           # odds (32k x odd), evens 12.5 dB down, half-orders 15 dB down
            pe[A_] = _lines([(64000.0, 32000.0, A_), (64000.0, 0.0, A_ * ev), (32000.0, 16000.0, A_ * hv)])
            assert pe[A_]["present"] and pe[A_]["judged_rivals"] == [12800], (A_, pe[A_]["db"])       # the comb with its own families PASSES
        assert old_rule(pe[0.06]) and not old_rule(pe[0.2]), (pe[0.06]["db"], pe[0.2]["db"])            # the old rule refused the STRONGER comb
        p40 = _qp(40000.0, 22.0); d64_ = p40["db"][64000]
        assert p40["present"] and d64_ >= PROOF_MIN_DB and d64_ - 3.0 < p40["db"][40000] < d64_, p40["db"]      # "beat every rival" refused this
        assert [r_["grid_hz"] for r_ in p40["independent_rasters"]] == [40000] and p40["judged_rivals"] == [12800], p40
        p16 = _qp(16000.0, 26.0)                                         # refused until 2026-12-21; a 16k raster cannot make the 64k score
        assert p16["present"] and p16["db"][16000] >= p16["db"][64000] - 3.0 and any(r_["grid_hz"] == 16000 for r_ in p16["independent_rasters"]), p16["db"]
        p16c = _qp(16000.0, 20.0)
        assert p16c["present"] and p16c["db"][16000] < p16c["db"][64000] - 3.0, p16c["db"]
        xi9, side9, _ = _sim(q_raster=(40000.0, 5000.0, 10.0)); p9 = os.path.join(td, "raster40.cs16"); xi9.tofile(p9)   # 12: PPS margin 3.8; 18: 2.7, refused
        r9 = solve(np.memmap(p9, dtype=np.int16, mode="r"), side9)
        assert r9["verdict"] == "PASS" and all(any(ir["grid_hz"] == 40000 for ir in q_["proof"]["independent_rasters"]) for q_ in r9["q"]), (r9["why"], [q_["proof"] for q_ in r9["q"]])
        xi10, side10, _ = _sim(q_raster=(16000.0, 5000.0, 10.0)); p10 = os.path.join(td, "raster16.cs16"); xi10.tofile(p10)
        r10 = solve(np.memmap(p10, dtype=np.int16, mode="r"), side10)
        assert all(q_["proof"]["present"] for q_ in r10["q"]) and not any("comb not proved" in w for w in r10["why"]), (r10["why"], [q_["proof"]["db"] for q_ in r10["q"]])
        # ^ the PROOF only: this raster (16k at 11 dB on the fold, per-line parity with the comb) also breaks the PPS slot fold, as the
        #   note above says of flat simulated rasters, and the solve then refuses on that test (MEASURED 2026-12-21: margin 1.2 dB < 3)
        raster_note = (f"rival rule: a 12.8k raster with no comb ({pm['db'][64000]:.1f} on 64k) REFUSES; a comb with evens and half-orders PASSES "
                       f"(16k {pe[0.06]['db'][16000]:.1f}/{pe[0.2]['db'][16000]:.1f} at 64k {pe[0.06]['db'][64000]:.1f}/{pe[0.2]['db'][64000]:.1f}; the old rule refused the stronger); "
                       f"a 40k raster at {p40['db'][40000]:.1f} and a 16k raster at {p16['db'][16000]:.1f} beside the comb PASS and are recorded")
        # 13. THE U8 READER, THE PPS EDGE RULE AND THE POSITION GUARD (2026-12-20), on one-stream RTL-like captures at 2.048 MS/s (u8,
        #     32,768-sample transfers, host NewHat), every one through load_capture so the sidecar's sample_type picks the dtype:
        F8 = 2.048e6
        def _u8(tag, fs_=F8, **kw):
            xi_, side_, truth_ = _sim(fs=fs_, fmt="U8_IQ", host=kw.pop("host", "NewHat"), xfer=32768, **kw)
            p_ = os.path.join(td, tag + ".iq"); xi_.tofile(p_); json.dump(side_, open(p_[:-3] + ".json", "w"))
            mm_, side_ = load_capture(p_); return solve(mm_, side_), side_, truth_, mm_
        def _terr(r_, side_, truth_):
            out_ = []
            for g_ in side_["segments"]:
                n_ = (g_["start"] + g_["end"]) // 2; w_, f_ = t_of(r_, n_); wt_, ft_ = truth_(n_); out_.append((w_ - wt_) * 1e9 + (f_ - ft_) * 1e9)
            return out_
        #  a. a compliant u8 capture PASSES, to a few ns, and the record names the format and the unmeasured quantum
        u_ok, s_ok, tr_ok, mm_ok = _u8("u8ok"); e_ok = _terr(u_ok, s_ok, tr_ok)
        assert u_ok["verdict"] == "PASS" and max(abs(e) for e in e_ok) < 10.0, (u_ok["why"], e_ok)
        assert u_ok["sample_type"] == "U8_IQ" and u_ok["retune_quantum"] is None and u_ok["transfer_mod_cell_ns"] == 0.0, u_ok
        assert u_ok["retune_slip"]["retune_calls"] == [0, 1, 1] and u_ok["segment_offsets"] == {"0": 0, "1": 2, "2": 4}, u_ok.get("retune_slip")
        #  b. the in-band harmonic cap FIRES: the same anchor without it (kmax 96 past Nyquist) reads the aliased-label sawtooth
        g0_ = s_ok["segments"][0]; a0_, b0_ = g0_["start"] + int(SETTLE_S * F8), g0_["end"]; src_ = source(mm_ok)
        f0_ = folded_families(src_, a0_, b0_, F8, top=1)[0][0]
        rms_cap = q_fit(fine_series(src_, a0_, b0_, 0, F8, f0_), F8)["rms_ns"]; rms_old = q_fit(fine_series(src_, a0_, b0_, 0, F8, f0_, fr_max=None), F8)["rms_ns"]
        src_.close(); assert rms_cap < 5.0 and rms_old > ANCHOR_RMS_MAX_NS, (rms_cap, rms_old)
        #  c. a lost transfer (32,768 samples, a whole number of cells at this rate: the anchors cannot see it) is REFUSED BY NAME,
        #     never located with the Airspy's 8192; the position guard sees it too, at the anchor after it
        u_l, _, _, _ = _u8("u8loss", drop_at=(s_ok["segments"][1]["start"] + 1000, 32768))
        assert u_l["verdict"] == "FAIL" and any("UNMEASURED" in w for w in u_l["why"]) and "retune_loss" not in u_l, u_l["why"]
        assert any(w.startswith("Q2: the chosen PPS edge sits") for w in u_l["why"]), u_l["why"]
        #  d. a SYMMETRIC PPS (the two edges fold equal) PASSES on a host whose edge separation is stated, with Q0 on the whole-second
        #     edge and Q2 on the half: test 3 counts 2.5 s and t_of keeps the truth; the same capture from an UNLISTED host is refused
        u_s, s_s, tr_s, _ = _u8("u8sym", pps_sym=True, pps_amps={0: (2.6, 2.0), 2: (2.0, 2.6)}); e_s = _terr(u_s, s_s, tr_s)
        assert u_s["verdict"] == "PASS" and [q_["second"]["edge"] for q_ in u_s["q"]] == ["whole", "half"], (u_s["why"], [q_.get("second") for q_ in u_s["q"]])
        assert u_s["tests"]["3_pps_vs_comb"]["pairs"][0]["seconds"] == 2.5 and max(abs(e) for e in e_s) < 10.0, (u_s["tests"]["3_pps_vs_comb"], e_s)
        assert all(q_["pps"]["partner"]["excused"] and abs(q_["pps"]["partner"]["offset_s"] - 0.5) < 1e-4 for q_ in u_s["q"]), [q_["pps"] for q_ in u_s["q"]]
        u_s2, _, _, _ = _u8("u8sym_unlisted", host="LonSky", pps_sym=True)
        assert u_s2["verdict"] == "FAIL" and any("PPS slot margin" in w for w in u_s2["why"]), u_s2["why"]
        #  e. a LATE STRUCTURE (31.5 ms after every whole second, 2,016 cells exactly, stronger than the PPS) wins every anchor's fold: test
        #     3 PASSES and the cell is right, so ONLY the position guard stands between it and marks 31.5 ms off; it must be the sole refusal
        u_t, _, _, _ = _u8("u8late", pps_late=(0.0315, 5.0))
        assert u_t["tests"]["3_pps_vs_comb"]["pass"] and u_t["verdict"] == "FAIL" and u_t["why"] and all("the chosen PPS edge sits +3" in w for w in u_t["why"]), u_t["why"]
        #  f. the sidecar's sample_type is required, and must match the file's dtype
        bad_ = dict(s_ok); bad_.pop("sample_type")
        try: sample_format(bad_); raise AssertionError("a sidecar with no sample_type was read")
        except ValueError: pass
        try: solve(mm_ok, dict(s_ok, sample_type="INT16_IQ")); raise AssertionError("a u8 capture was solved as int16")
        except ValueError: pass
        #  g-i. 2.4 MS/s, the rate every one-stream RTL item runs (Survey's and the lead's review, 2026-12-20), so the deployed path is a
        #     path this selftest ran.  A cell is 37.5 samples there and a lost 32,768-sample transfer moves fine time 2,917 ns mod cell.
        #     The PPS here is 4x the comb (margins about 7 to 9 dB; BBG0's measured PPS is 15 dB over a comb edge): the fold's 2 us bins
        #     cost a straddling PPS edge up to 2.9 dB in this sim while the comb-edge rivals keep their best-aligned bin (a pre-existing
        #     bias, found here, not changed here), so the default 2x PPS sits on the 3 dB gate at one anchor.
        F24 = 2.4e6; A24 = {0: (4.0, 4.0), 2: (4.0, 4.0)}
        u_24, s_24, tr_24, mm_24 = _u8("u8ok24", fs_=F24, pps_amps=A24); e_24 = _terr(u_24, s_24, tr_24)
        assert u_24["verdict"] == "PASS" and max(abs(e) for e in e_24) < 10.0 and abs(u_24["transfer_mod_cell_ns"] - 2916.67) < 0.1, (u_24["why"], e_24, u_24["transfer_mod_cell_ns"])
        u_24l, _, _, _ = _u8("u8loss24", fs_=F24, pps_amps=A24, drop_at=(s_24["segments"][1]["start"] + 1000, 32768))
        assert u_24l["verdict"] == "FAIL" and any("UNMEASURED" in w for w in u_24l["why"]) and "retune_loss" not in u_24l, u_24l["why"]
        g24 = s_24["segments"][0]; dq_ = (g24["start"] + int(0.6 * (g24["end"] - g24["start"])), 32768)
        u_24q, _, _, _ = _u8("u8lossQ24", fs_=F24, pps_amps=A24, drop_at=dq_)       # a loss INSIDE an anchor: at 2.4 MS/s its fit breaks
        assert any(w.startswith("Q0: anchor fit rms") for w in u_24q["why"]) and any("UNMEASURED" in w for w in u_24q["why"]), u_24q["why"]
        u_20q, _, _, _ = _u8("u8lossQ20", pps_amps=A24, drop_at=(s_ok["segments"][0]["start"] + int(0.6 * (s_ok["segments"][0]["end"] - s_ok["segments"][0]["start"])), 32768))
        assert u_20q["verdict"] == "FAIL" and not any(w.startswith("Q0: anchor fit rms") for w in u_20q["why"]), u_20q["why"]   # ... at 2.048 it cannot
        rms24q, rms20q = u_24q["q"][0]["anchor"]["rms_ns"], u_20q["q"][0]["anchor"]["rms_ns"]
        #  j-m. THE RTL RETUNE SLIP (2026-12-20): every u8 sim above LOSES RTL_RETUNE_SLIP samples at each recorded retune, as BBG0 does
        #     (captures A, B, C), and passes only because the slip is COUNTED from the record.  Here the count FIRES both ways and
        #     follows the record, not the segment's position (the lead's review).
        assert u_24["segment_offsets"] == {"0": 0, "1": 2, "2": 4} and u_24["x"][0]["retune_correction"]["method"] == "count-slip", u_24["x"][0].get("retune_correction")
        #  j. no count (the sidecar's 'direct' removed): refused by name, and the closure carries the whole uncounted slip (4 samples,
        #     1,667 ns) where the counted one closes to a few ns
        s_nod = dict(s_24); s_nod.pop("direct"); r_nod = solve(mm_24, s_nod)
        assert r_nod["verdict"] == "FAIL" and any("no 'direct'" in w for w in r_nod["why"]), r_nod["why"]
        cl_nod = max(abs(p_["closure_ns"]) for p_ in r_nod["tests"]["4_closure"]["pairs"]); cl_24 = max(abs(p_["closure_ns"]) for p_ in u_24["tests"]["4_closure"]["pairs"])
        assert 1500 < cl_nod < 1800 and cl_24 < 20, (cl_nod, cl_24)
        #  k. a MISCOUNT (a dongle slipping 3 per retune, counted as 2), in the two regimes test 4 has.  With the excursion on the
        #     BRIDGE (no comb at X) its marks would move (the bridge carries the count) and test 4's 50 ns REFUSES it; with the excursion
        #     on its OWN comb test 4 is the cell-integer check, the miscount PASSES it, and no mark moves: every segment's fine time is
        #     its own comb's and the cell integer tolerates a quarter cell.  Comb-minus-bridge is blind to an EVEN miscount (the X's
        #     error sits halfway between the anchors'), so the closure is the only witness, and it is recorded either way.
        u_k1, _, _, _ = _u8("u8slip3b", fs_=F24, pps_amps=A24, slip=3, x_comb_amp=0.0)
        assert u_k1["verdict"] == "FAIL" and any(w.startswith("test 4: closure") for w in u_k1["why"]) and u_k1["x"][0]["fine_time"]["source"] == "bridge", u_k1["why"]
        cl_k = max(abs(p_["closure_ns"]) for p_ in u_k1["tests"]["4_closure"]["pairs"])
        u_k2, s_k2, tr_k2, _ = _u8("u8slip3c", fs_=F24, pps_amps=A24, slip=3); e_k2 = _terr(u_k2, s_k2, tr_k2)
        cl_k2 = max(abs(p_["closure_ns"]) for p_ in u_k2["tests"]["4_closure"]["pairs"])
        assert u_k2["x"][0]["fine_time"]["source"] == "comb_at_X" and u_k2["verdict"] == "PASS" and 700 < cl_k2 < 950 and max(abs(e) for e in e_k2) < 10.0, (u_k2["why"], cl_k2, e_k2)
        #  l. TWO retunes recorded before Q2 (6 samples lost before it) PASS with retune_calls in the record; the same capture with the
        #     field stripped is read the live way (one call per segment, 4 samples) and FAILS.  The excursion has no comb, so its mark
        #     rides the bridge and test 4 is the 50 ns check (on its own comb the miscount would pass harmlessly: case k)
        u_l2, s_l2, tr_l2, mm_l2 = _u8("u8calls", fs_=F24, pps_amps=A24, calls=[0, 1, 2], calls_field=True, x_comb_amp=0.0); e_l2 = _terr(u_l2, s_l2, tr_l2)
        assert u_l2["verdict"] == "PASS" and u_l2["segment_offsets"] == {"0": 0, "1": 2, "2": 6} and max(abs(e) for e in e_l2) < 10.0, (u_l2["why"], e_l2)
        s_l3 = json.loads(json.dumps(s_l2))
        for g_ in s_l3["segments"]: g_.pop("retune_calls")
        r_l3 = solve(mm_l2, s_l3)
        assert r_l3["verdict"] == "FAIL" and any(w.startswith("test 4: closure") for w in r_l3["why"]) and r_l3["segment_offsets"] == {"0": 0, "1": 2, "2": 4}, (r_l3["why"], r_l3["segment_offsets"])
        #  m. refused by name before any count: direct sampling, an unmeasured rate, a segment with no call record
        assert rtl_retune_slip(dict(s_24, direct=2), F24, s_24["segments"])[0] is None
        assert "measured only at" in rtl_retune_slip(s_24, 2.88e6, s_24["segments"])[1]
        segs_nc = [dict(g_) for g_ in s_24["segments"]]; segs_nc[1].pop("call_count")
        assert rtl_retune_slip(s_24, F24, segs_nc)[0] is None and retune_calls(segs_nc[0]) == 0
        u8_note = (f"; u8 (one-stream RTL, 2.048 MS/s): PASS to {max(abs(e) for e in e_ok):.1f} ns, anchor {rms_cap:.2f} ns capped against {rms_old:.0f} ns "
                   f"with aliased harmonics, a lost 32,768-sample transfer refused by name; a symmetric PPS PASSES on either edge (test 3 2.5 s, "
                   f"t_of within {max(abs(e) for e in e_s):.1f} ns) and is refused from an unlisted host; a late structure winning every fold is "
                   f"refused by the position guard alone ({u_t['q'][0]['second']['position_ms']:+.1f} ms); a missing or mismatched sample_type raises; "
                   f"at 2.4 MS/s (the deployed rate) PASS to {max(abs(e) for e in e_24):.1f} ns, a lost transfer refused by name, and a loss inside an "
                   f"anchor breaks its fit ({rms24q:.0f} ns, refused) where at 2.048 MS/s the same loss reads {rms20q:.1f} ns; the RTL retune slip "
                   f"({RTL_RETUNE_SLIP} per recorded retune) is counted in every u8 case (uncounted, the closure carries {cl_nod:.0f} ns and the capture is "
                   f"refused by name); a 3-sample slip counted as 2 FAILS test 4 with the excursion on the bridge ({cl_k:.0f} ns) and passes the cell-integer "
                   f"check on its own comb ({cl_k2:.0f} ns) with every mark within {max(abs(e) for e in e_k2):.1f} ns; two recorded retunes before one "
                   f"segment PASS (t_of within {max(abs(e) for e in e_l2):.1f} ns) and FAIL when read as one; direct sampling, an unmeasured rate and a "
                   "missing call record are refused by name")
        # 14. THE FOLD'S BIN PHASE (2026-12-20): the PPS margin and the refined edge must not depend on where the 2 us bin grid falls.
        #     Moving the fold's start through one bin, the 2-bin score (PPS_SCORE_BINS) holds the margin's swing under 0.5 dB and the
        #     edge under 0.1 sample; the old 1-bin score (span=1) FIRES the defect on the same data: a margin swing over 2 dB at 2.4 MS/s
        #     (a straddling PPS edge loses power, its comb-edge rivals do not) and an edge spread over 1 sample at 6 MS/s (seed out of reach).
        def _phase(src_, g_, fs_, span_):
            a_, b_ = g_["start"] + int(SETTLE_S * fs_), g_["end"]; r_ = comb_rate(src_, a_, b_, fs_)["r"]; d_ = max(1, int(round(fs_ * 2e-6)))
            ps_ = [pps_cell(src_, a_ + k, b_, 0, fs_, r_, edge_sep_s=0.5, span=span_) for k in range(d_ + 1)]
            m_ = [p_["margin_db"] for p_ in ps_]; e_ = [p_["edge_sample"] for p_ in ps_]; return max(m_) - min(m_), max(e_) - min(e_)
        _, s_24d, _, mm_24d = _u8("u8phase24", fs_=F24); src24 = source(mm_24d); src6 = source(mm)
        ph14 = {(lab, sp): _phase(sr_, g_, f_, sp) for lab, sr_, g_, f_ in (("2.4", src24, s_24d["segments"][0], F24), ("6", src6, side["segments"][0], side["rate_hz"]))
                for sp in (1, 2)}
        src24.close(); src6.close()
        assert ph14[("2.4", 2)][0] < 0.5 and ph14[("6", 2)][0] < 0.5 and ph14[("2.4", 2)][1] < 0.1 and ph14[("6", 2)][1] < 0.1, ph14
        assert ph14[("2.4", 1)][0] > 2.0 and ph14[("6", 1)][1] > 1.0, ph14                 # the old score FIRES on the same data
        #     and the reach guard: under half a comb-edge spacing at every rate in use, RAISES where it is not (1.024 MS/s: 10 >= 8),
        #     before any sample is read
        assert [refine_reach(PPS_SCORE_BINS, max(1, int(round(f_ * 2e-6))), f_) for f_ in (10e6, 6e6, 2.4e6, 2.048e6)] == [43, 27, 13, 11]
        try: pps_cell(lambda i_, j_: None, 0, 10 ** 6, 0, 1.024e6, 1.0); raise AssertionError("a reach over half a comb-edge spacing was accepted")
        except ValueError as ex_: assert "half a comb-edge spacing" in str(ex_), ex_
        u8_note += (f"; the fold's bin phase: margin swing {ph14[('2.4', 1)][0]:.1f} -> {ph14[('2.4', 2)][0]:.2f} dB (2.4 MS/s) and refined-edge "
                    f"spread {ph14[('6', 1)][1]:.1f} -> {ph14[('6', 2)][1]:.2f} samples (6 MS/s) with the 2-bin score")
        # 15. THE RATE ENVELOPE (2026-12-20; Survey's finding from TimeHat's runaway, where bbgld slewed the PHC to -55.7 ppm and wms
        #     refused every capture): the anchors and excursions fold, prove and pick families at the MEASURED receiver-vs-PHC rate.
        #     At -160 and +100 ppm (6 MS/s, the Mini's plan, both signs) the capture PASSES with t_of within 10 ns of truth; and the
        #     -160 ppm anchor folded at the NOMINAL period (r = 1, the code before this date) FIRES: its coherence falls under COH_MIN.
        env = {}
        for e_ in (-160e-6, 100e-6):
            xe, se, te = _sim(eps=e_); pe = os.path.join(td, f"eps{e_ * 1e6:+.0f}.cs16"); xe.tofile(pe)
            mme = np.memmap(pe, dtype=np.int16, mode="r"); re_ = solve(mme, se); ee = []
            for g_ in se["segments"]:
                n_ = (g_["start"] + g_["end"]) // 2; w_, f_ = t_of(re_, n_); wt_, ft_ = te(n_); ee.append((w_ - wt_) * 1e9 + (f_ - ft_) * 1e9)
            assert re_["verdict"] == "PASS" and max(abs(x_) for x_ in ee) < 10.0, (e_, re_["why"], ee)
            env[e_] = {"err": max(abs(x_) for x_ in ee), "proof": re_["q"][0]["proof"]["db"][64000], "x": re_["x"][0]["fine_time"]["source"]}
            if e_ < 0:
                g_ = se["segments"][0]; a_, b_ = g_["start"] + int(SETTLE_S * se["rate_hz"]), g_["end"]; srce = source(mme)
                env["coh_nominal"] = _q_anchor(srce, a_, b_, 0, se["rate_hz"], 1.0)["coh"]
                env["coh_rate"] = _q_anchor(srce, a_, b_, 0, se["rate_hz"], re_["q"][0]["rate"]["r"])["coh"]; srce.close()
                assert env["coh_nominal"] < COH_MIN <= env["coh_rate"], env
            del mme
        u8_note += (f"; the rate envelope: at -160 and +100 ppm PASS with t_of within {env[-160e-6]['err']:.1f} and {env[100e-6]['err']:.1f} ns "
                    f"(Q proof {env[-160e-6]['proof']:.1f} dB on the shorter slices; X on {env[-160e-6]['x']}), and the -160 ppm anchor folded "
                    f"at the nominal period FIRES (coherence {env['coh_nominal']:.2f} against {env['coh_rate']:.3f} at the measured rate)")
        side5 = dict(side, transport={"verdict": "FAIL", "why": ["libairspy dropped 65536"], "test1_counts": {"pass": False}, "test2_count_vs_phc": {"pass": True}})
        assert solve(mm, side5)["verdict"] == "FAIL"
    print(f"wms selftest OK -- clean stream PASS, t_of within {max(abs(e) for e in errs):.1f} ns of truth at three samples, comb proved "
          f"64k over rivals on every Q; comb-at-X picks the coherent family (the strongest power, an unrelated line set, has coherence "
          f"{pw['coh']:.2f}) and reads the injected band delay (-3.9 ns) as {d_sim:+.1f} ns (tol {tol:.1f}); a 1,000-sample loss FAILS test 3 "
          f"({g3['gap_samples']:+.0f} samples, not a quantum, remainder printed); 8192-sample retune losses at retune 1, at retune 2 and 2 x at retune 1 are LOCATED by comb-at-X and corrected (PASS, t_of within 10 ns); location from ONE build, the analytic score of every assignment within 25 ns of its own build at 6 and 10 MS/s, the edges decided on BUILT scores ({'; '.join(edge_note)}), the by-construction boundary at 13 blocks (10 MS/s) and 9 (6 MS/s), both sides, and an 18-block loss at 10 MS/s refused with no build; peak RSS {mem_mb:.0f} MB on a 10 MS/s Q 5 s / X 13 s / Q 5 s capture (MadHat's plan) solved in a child (bound {MEM_MAX_MB}, VmHWM); with the logged test-2 steps resolved against them (a step inside the Q bracket is explained, its floor-shift residual recorded and flagged at half a quantum; a step at a retune outside the Q bracket is FATAL; a step with NO loss and test 3 passing inside the bracket is the floor moving, explained); with no comb at X the loss is refused as not locatable (two Q, and three Q: test 4 checks the total and cannot assign); a 6-sample slip FAILS test 4 ({t4['closure_ns']:+.0f} ns; clean closure {c4:+.1f} ns); "
          "a transport FAIL is a FAIL; " + raster_note + u8_note + "; " + ra_note)


def main():
    if "--selftest" in sys.argv: _selftest(quick="--quick" in sys.argv); return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cs16"); ap.add_argument("--side", default=None); ap.add_argument("--json", default=None)
    a = ap.parse_args(); mm, side = load_capture(a.cs16, a.side); r = solve(mm, side)
    out = json.dumps(r, default=float, allow_nan=False)
    if a.json: open(a.json, "w").write(out)
    print(json.dumps({"verdict": r["verdict"], "why": r["why"], "wms_id": r["wms_id"],
                      "q": [{"i": q["i"], "proof64k": q.get("proof", {}).get("db", {}).get(64000), "r_ppm": q.get("rate", {}).get("r_ppm"),
                             "pps_db": q.get("pps", {}).get("db"), "margin_db": q.get("pps", {}).get("margin_db"), "second_margin_s": q.get("second", {}).get("margin_s")} for q in r["q"]],
                      "x": [{"i": x["i"], "fam": x.get("comb_at_x"), "band_delay": x.get("band_delay")} for x in r["x"]]}, default=float))


if __name__ == "__main__":
    main()
