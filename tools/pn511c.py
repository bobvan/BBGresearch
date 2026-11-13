#!/usr/bin/env python3
"""pn511c -- continuous-arm STEP 1 reducer (docs/design/continuous-arm.md; Bob's go 2026-11-08; the lead writes, Survey reviews).

CAUSAL, PER HOST, FILE-ONLY.  Tails the newest contobs standing segment (~/contobs/standing/<Host>-<serial>-ch<N>-*), and each
time a NEW tie row lands in its ties.jsonl, maps the UHF stretch between the previous tie and this one with tt6's arithmetic
(tools/contobs_reduce/ttcore.py: pilot carry, the counted 2-sample retune, tt6's field gate and tie gate, the wrapped closure
spread between the ties) and appends one row per 30 s interval to a CSV.  Reads contobs's files only: touches no radio, pin or
bbgld state.  Bounded: it never loads a whole-day file -- chunks/fields are read from byte offsets, pilot500.c64 by slice.

WHAT IS NOT tt6 (each flagged in the output):
  * nu (PHC-minus-carrier rate) is CAUSAL: tt6's median-|closure| grid, NARROW (+-10 ppb around the last accepted nu) only
    while bbgld is LOCKED (its EXTINT log's exec_mode at the tie) and the tie-local prior (pilot end-slope minus eps_tie; tt6
    CHECK 2) agrees with it to 5 ppb; else WIDE (+-100 ppb around the prior) with the closure history reset (nu_window).
  * pairs are mapped ONE TIE LATE so a drop reported anywhere from tie a through the next tie invalidates the pair.
  * the ABSOLUTE CELL.  tt6 anchors each chain block to host time (to ~ms; "the cell is arbitrary per block").  Here a
    pluggable ANCHOR gives the PHC time of each tie from the SDP0 1 s transition; the block's first tie is placed in the cell
    nearest the anchor and every later tie's anchor residual is checked against the block's first (a whole-cell chain slip,
    e.g. an unreported 32-sample loss, is invisible to the wrapped closure and shows only here: cell_jump breaks the chain).
    ⚠ ONLY A VALIDATED ANCHOR ACTS.  contobs_tie's sdp0_rise_sample is UNVALIDATED and only REPORTED (cell_resid_ns): the
    11-08 replay put it 200-244 samples after the epoch start on most MadHat ties (the retune transient, as Caleb read it),
    so it cannot place a cell; with it the chain is tt6's host-time chain and cell_claim is 0.  Caleb's sdp0_edge() plugs in
    via ANCHORS.  rise = -1 / None -> anchor_src "none", cell_claim 0, chain anchored by host time AS tt6 (stated, not silent).
  * a drop REPORTED between a tie's iref and the next stretch breaks the chain (tt6 only looks after a segment).
  * a cell_jump segment's rows keep the record but carry no z.
  * tt6's path-hop gate (|field - 61 s running median of 1 s medians| < 500 ns) applied per site to z, not to a two-site D.
  * f_sb monitor (Caleb): fsb_pred_hz = 28.8 MHz * |eps_tie|; state separated (>1 ppm) / crowded (0.05-1) / alarm (0.017-0.05)
    / slowbeat (<0.017).  No row is `resolving` from a tie in slowbeat.

z_ns: per field, its PHC time folded on the ATSC field period TF (tt5's field phase), unwrapped continuously within a chain
block; the row is the interval mean, sigma = sd / sqrt(n).  Single-site: no two-site D is formed (the FoB1 geometry rule).

  pn511c.py --host MadHat [--base ~/contobs/standing] [--out ~/pn511c/<host>-pn511c-obs.csv] [--extint /var/lib/bbgld] [--once]
  pn511c.py --selftest
LIVE (non-root): tails the newest <base>/<host>-*-ch*-* segment from its newest tie and follows a rollover to a new segment
(a new chain); --out defaults to ~/pn511c/<host>-pn511c-obs.csv because /var/lib/bbgld is root-owned.
"""
import argparse, csv, glob, json, os, sys, time
from fractions import Fraction
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "contobs_reduce")); sys.path.insert(0, HERE)
import ttcore as tc
from contobs import pilot_phase, DEC as C_DEC, DEC2 as C_DEC2

P = tc.P; TF = tc.TF
TF_EXACT = Fraction(313 * 832 * 286, 4500000 * 684)                 # = 313*832/RS exactly, RS = 4.5e6*684/286
INTERVAL_S = 30.0; NU_WIN = 10e-9; NU_WIN_WIDE = 100e-9; NU_DEPART = 5e-9; NU_MIN = 6; NU_HIST = 50; MARGIN_S = 3.9e-6; JUMP = P / 4
# UNEXPLAINED-CHANGE THRESHOLD SCALED TO THE HOST'S OWN SCATTER (the lead, 2026-11-13; CLAUDE.md: gate on a multiple of the run's
# own spread, never a constant).  The end-prior difference qb - qa has a per-host noise: MEASURED on the 11-10 day segments,
# MAD-sd 1.71 ppb on MadHat and 3.82 ppb on NewHat, so the fixed 5 ppb was 2.9 sd on MadHat (0.8 % of pairs refused) and 1.3 sd
# on NewHat (22.7 % refused).  With the gate off, NewHat's refused pairs at 5-8 ppb map as well as its accepted ones (line-fit
# residual of the 30 s rows: median 71.4 vs 71.0 ns, p90 189 vs 201); 8-12 ppb has a worse tail (p90 288 ns, bow 533 ns).
# Rule: threshold = DEP_K x MAD-sd of the last DEP_HIST LOCKED, command-free pairs' (qb - qa) -- ALL of them, refused ones
# included, or the estimate would be biased low by its own cut -- clamped to [NU_DEPART, DEP_MAX]; NU_DEPART until DEP_MIN_N
# pairs are in.  Causal: the pair being judged is not in its own estimate.  DEP_MAX keeps a real change (11-08: ~50 ppb;
# selftest l: 30 ppb) refused however noisy the host.
# VALIDATED ONLY TO 8 ppb (Survey's review, 11-13): the replay evidence covers 5-8 ppb.  Pairs at 8-12 ppb have a worse tail
# (p90 residual 277-292 ns against 89-125 ns, n = 16 over three NewHat days, in quiet and noisy hours alike) and 12-15 ppb
# was never examined; NewHat's scatter is non-stationary (the fan cycling the NIC crystal), so a large dq in a noisy hour
# may be a real nu excursion.  So a pair admitted with |dq| > DEP_VALID keeps its rows but is nu_provisional and never
# resolving -- the same standing as a split pair.
# The history is LOCKED pairs only, but the threshold is applied in every mode: in HOLDOVER and the others it is the last
# LOCKED estimate, on purpose (a non-LOCKED pair's dq is not prior noise, and nu_now already goes WIDE there).
DEP_K = 2.0; DEP_MAX = 15e-9; DEP_MIN_N = 20; DEP_HIST = 100; DEP_VALID = 8e-9
SPLIT_CLOSURE_STEP = True             # a split pair's closure goes in as a step at the command (mutant: False = spread linearly)
DROP_FWD = True                       # drop rule through the NEXT tie (mutant: False = only up to the stretch start)
# PATH-HOP GATE FROM THE PHYSICS (Survey's decision, 11-09): a hop is a DISCRETE jump between two correlation peaks of known
# separation, so drop a field only beyond HALF the measured peak separation for that (site, station).  No separation known ->
# the gate never fires.  The continuous 100-300 ns echo wander stays IN z (a slowly varying bias, later handled by sigma
# inflation from the echo metric, never by deleting rows).  A K x MAD gate was tried and rejected: FoB0's real echo population
# made any K cut it episodically, which ADDED noise (TDEV 2 min 17.5 -> 24.0 ns at K = 30).
HOP_SEP = {("NewHat", "ch33"): (1.031e-6, "2.1 samples at 2.048 MS/s, FoB1 second path (continuous-observation.md, run2)"),
           ("MadHat", "ch33"): (None, "none: BBG2's 488 ns samples merge FoB0's echoes into one peak, no discrete hop"),
           ("SynthHat", "ch33"): (1.031e-6, "selftest")}
CMD_PPB = 1000.0                      # an applied frequency this far from the pair's LOCKED median = a commanded slew
CMD_MODES = ("STARTING", "ACQUIRING", "RECOVERING")
COLS = ["t_mid_unix", "host", "station", "z_ns", "sigma_ns", "n_fields", "n_hop_segment", "hop_frac_segment", "hop_basis", "tie_a_iref", "tie_b_iref", "chain_block", "nu_ppb",
        "nu_provisional", "nu_window", "nu_alias", "cmd_split", "exec_mode", "closure_ns", "anchor_src", "cell_claim", "cell_resid_ns", "cell_jump", "cell_margin_low", "resolving",
        "eps_tie_ppm", "fsb_pred_hz", "fsb_state", "segment", "dq_ppb", "dq_thr_ppb"]


def fsb_state(eps_ppm):
    e = abs(float(eps_ppm))
    return "separated" if e > 1.0 else "crowded" if e >= 0.05 else "alarm" if e >= 0.017 else "slowbeat"


# ---------------------------------------------------------------- anchors: tie row -> (PHC time rel T_REF, sigma, src, validated)
def anchor_rise(tie, ctx):
    """DEFAULT, UNVALIDATED: contobs_tie's sdp0_rise_sample taken as the PHC second boundary.  T(iref) = S + (iref - rise) /
    (FS (1 + eps_tie)), S = the whole second nearest the host time at the rise (host ~ PHC to ms).  None if rise is -1/None."""
    r = tie.get("sdp0_rise_sample")
    if r is None or r == -1: return None
    FS = ctx["FS"]; th_r = float(np.interp(r, ctx["n0"], ctx["th"]))
    S = np.round(th_r + (tc.T_REF % 1.0)) - (tc.T_REF % 1.0)       # whole PHC/UTC seconds, relative to T_REF
    return S + (tie["iref"] - r) / (FS * (1 + tie["eps_tie_ppm"] * 1e-6)), 977e-9 / np.sqrt(12), "sdp0_rise_sample(UNVALIDATED)", False


def anchor_sdp0_edge(tie, ctx):
    """HOOK for Caleb's fixed sdp0_edge(): when it writes {"sdp0_edge": {"sample": .., "sigma_s": .., "validated": true}} into
    the tie row, this uses it.  Absent -> None (no fallback)."""
    e = tie.get("sdp0_edge")
    if not e or e.get("sample") in (None, -1): return None
    FS = ctx["FS"]; th_r = float(np.interp(e["sample"], ctx["n0"], ctx["th"]))
    S = np.round(th_r + (tc.T_REF % 1.0)) - (tc.T_REF % 1.0)
    return S + (tie["iref"] - e["sample"]) / (FS * (1 + tie["eps_tie_ppm"] * 1e-6)), float(e.get("sigma_s", 1e-6)), "sdp0_edge", bool(e.get("validated"))


ANCHORS = [anchor_sdp0_edge, anchor_rise]     # first that answers wins


def anchor_of(tie, ctx):
    for f in ANCHORS:
        a = f(tie, ctx)
        if a is not None: return a
    return None


# ---------------------------------------------------------------- bounded file access
def read_new_lines(path, off):
    """JSON rows appended since byte offset off; only COMPLETE lines.  Returns (rows, new offset)."""
    if not os.path.exists(path): return [], off
    with open(path, "rb") as f:
        f.seek(off); buf = f.read()
    k = buf.rfind(b"\n")
    if k < 0: return [], off
    rows = []
    for l in buf[:k + 1].splitlines():
        if l.strip(): rows.append(json.loads(l))
    return rows, off + k + 1


def read_lines_until(path, off, key, limit):
    """Complete JSON rows from byte offset off while row[key] <= limit; returns (rows, offset of the first row NOT taken).
    Bounded: a replay or a catch-up never holds more than one tie interval of rows."""
    rows = []
    if not os.path.exists(path): return rows, off
    with open(path, "rb") as f:
        f.seek(off)
        while True:
            p = f.tell(); l = f.readline()
            if not l or not l.endswith(b"\n"): return rows, p
            if not l.strip(): continue
            r = json.loads(l)
            if r[key] > limit: return rows, p
            rows.append(r)


def seek_jsonl(path, key, value):
    """Byte offset of the first COMPLETE line whose row[key] >= value (rows sorted by key), by bisection: bounded start."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        def line_at(pos):
            f.seek(pos)
            if pos: f.readline()
            p = f.tell(); l = f.readline()
            return p, (json.loads(l) if l.strip() else None)
        lo, hi = 0, size
        while hi - lo > 4096:
            mid = (lo + hi) // 2; p, r = line_at(mid)
            if r is None or r[key] >= value: hi = mid
            else: lo = mid
        p, r = line_at(lo)
        while r is not None and r[key] < value:
            p2 = f.tell(); l = f.readline()
            if not l.strip(): return f.tell()
            r = json.loads(l); p = p2
        return p


def pilot_slice(d, rows, chunk):
    """pilot_phase on a BOUNDED slice: rows must be the contiguous chunk rows i0..i1 (n0 = i*chunk).  Rebases n0 so
    pilot_phase's contiguity assert holds, reads the matching pilot500 slice, and returns GLOBAL sample indices."""
    i0 = rows[0]["n0"] // chunk; per = chunk // C_DEC // C_DEC2
    rb = [dict(r, n0=r["n0"] - i0 * chunk) for r in rows]
    p = np.fromfile(d + "pilot500.c64", np.complex64, count=len(rows) * per, offset=i0 * per * 8)
    gi, ph = pilot_phase(p, rb, chunk)
    return gi + i0 * chunk, ph


# ---------------------------------------------------------------- the reducer
class Reducer:
    def __init__(self, host, seg_dir, out, state=None, extint=None, hop_sep=False):
        self.host = host; self.d = seg_dir.rstrip("/") + "/"; self.out = out; self.state_path = state
        self.m = json.load(open(self.d + "meta.json")); self.FS = self.m["FS"]; self.CH = self.m["CHUNK"]
        self.station = f"ch{self.m.get('chan', '?')}"
        self.off = {"chunks": 0, "fields": 0, "events": 0, "ties": 0}
        self.C = []; self.F = []; self.trans_hi = []; self.drops = set(); self.ties = []
        self.closures = []; self.T = {}; self.block = 0; self.ref = {}; self.zlast = {}; self.prev_tie = None
        self.mode = ModeSource(extint); self.nu_acc = None; self.pend = None; self.hops = []; self.dq = []
        self.keep_fields = None      # selftest hook: a list to receive (host time, z, is_split) of every reported field
        sep = HOP_SEP.get((host, self.station), (None, "none: no separation measured for this site/station"))
        self.hop_sep, self.hop_why = (sep if hop_sep is False else (hop_sep, "set by caller"))
        self.hop_basis = (f"{host}/{self.station} sep {self.hop_sep * 1e9:.0f} ns, drop > {self.hop_sep * 5e8:.0f} ns ({self.hop_why})"
                          if self.hop_sep else f"{host}/{self.station} none ({self.hop_why})")

    def start_at_latest_tie(self):
        """Fresh start mid-segment: begin at the newest tie (bounded; nothing before it is read)."""
        rows, _ = read_new_lines(self.d + "ties.jsonl", 0)
        good = [r for r in rows if "skip" not in r]
        self.off["ties"] = os.path.getsize(self.d + "ties.jsonl")
        if not good: self.off["ties"] = 0; return
        t0 = good[-1]; self.ties = [t0]; self.prev_tie = t0
        n_lo = max(0, (t0["n0"] // self.CH) * self.CH)
        self.off["chunks"] = seek_jsonl(self.d + "chunks.jsonl", "n0", n_lo)
        self.off["fields"] = seek_jsonl(self.d + "fields.jsonl", "g", n_lo)
        ev, self.off["events"] = read_new_lines(self.d + "events.jsonl", 0); self._events(ev)

    def _events(self, ev):
        for e in ev:
            if e.get("ev") == "transition": self.trans_hi.append(e["hi"])
            if e.get("ev") == "drop" and e.get("n0") != 31 * self.CH: self.drops.add(e["n0"])
        self.trans_hi.sort()

    def poll(self):
        """Read what is new; process each newly arrived gated tie.  Returns rows written."""
        e, self.off["events"] = read_new_lines(self.d + "events.jsonl", self.off["events"]); self._events(e)
        t, self.off["ties"] = read_new_lines(self.d + "ties.jsonl", self.off["ties"])
        n = 0
        for tie in sorted([r for r in t if "skip" not in r], key=lambda r: r["iref"]):
            lim = tie["n0"] + tie.get("nch", 4) * self.CH            # read only up to this tie's epoch end: bounded
            c, self.off["chunks"] = read_lines_until(self.d + "chunks.jsonl", self.off["chunks"], "n0", lim); self.C += c
            f, self.off["fields"] = read_lines_until(self.d + "fields.jsonl", self.off["fields"], "g", lim); self.F += f
            self.ties.append(tie)
            # ONE TIE LATE (Survey 11-09): the pair (a, b) is mapped when the NEXT tie c arrives, so a drop REPORTED anywhere
            # up to c (reports lag the loss) can still invalidate it
            if self.pend is not None:
                n += self.process(self.pend[0], self.pend[1], tie); self._trim(self.pend[1]["n0"])
            self.pend = (self.prev_tie, tie) if self.prev_tie is not None else None
            self.prev_tie = tie
        return n

    def flush(self):
        """End of a replay: map the last pending pair (no next tie: drops through end of data count)."""
        n = self.process(self.pend[0], self.pend[1], None) if self.pend is not None else 0
        self.pend = None; return n

    def _trim(self, n_keep):
        self.C = [r for r in self.C if r["n0"] >= n_keep - self.CH]
        self.F = [r for r in self.F if r["g"] >= n_keep - self.CH]
        self.ties = self.ties[-5:]

    def _ctx(self):
        C = self.C; n0 = np.array([r["n0"] for r in C]); th = np.array([r["t"] for r in C]) - tc.T_REF
        mode = np.array([r.get("mode", "uhf") for r in C]); th_ = np.array(self.trans_hi)
        R = lambda n: np.searchsorted(th_, n, "right")
        ties = sorted(self.ties, key=lambda r: r["iref"]); bad = tc.tie_gate(ties); ties = [x for x in ties if x not in bad]
        d = self.d; CH = self.CH; rows = C
        gi_ph = pilot_slice(d, rows, CH) if rows else (np.array([]), np.array([]))
        def PL(lo, hi):
            gi, ph = gi_ph; k = (gi >= lo) & (gi < hi); return gi[k], ph[k] - ph[k][0]
        g = np.array([r["g"] for r in self.F]); far = np.array([r.get("far", 0) for r in self.F]); rel = np.array([r.get("relock", 0) for r in self.F])
        return dict(m=self.m, FS=self.FS, nom=self.m["pilot_nominal_hz"], dmix=self.m["pilot_mix_hz"] - self.m["pilot_mix_nominal_hz"],
                    PL=PL, n0=n0, th=th, R=R, drops=self.drops, g=g, far=far, rel=rel, ties=ties,
                    ti=np.array([x["iref"] for x in ties]), h=self.host, mode=mode), bad

    def depart_thr(self):
        """The unexplained-change threshold for the NEXT pair, from the pairs already seen (see DEP_K)."""
        if len(self.dq) < DEP_MIN_N: return NU_DEPART
        d = np.array(self.dq); sd = 1.4826 * float(np.median(np.abs(d - np.median(d))))
        return float(min(max(DEP_K * sd, NU_DEPART), DEP_MAX))

    def nu_now(self, prior, closure, mode):
        """Causal nu (Survey 11-09): NARROW (+-NU_WIN around the last accepted nu, over the closures since the last reset)
        only while bbgld is LOCKED and the tie-local prior agrees with the last accepted nu to NU_DEPART; otherwise WIDE
        (+-NU_WIN_WIDE around the prior) with the closure history RESET to this one -- a PHC frequency move (11-08: ~50 ppb
        in HOLDOVER) makes the old closures describe a different nu.  Returns (nu, provisional, window label)."""
        why = ("first" if self.nu_acc is None else "mode " + mode if mode != "LOCKED"
               else "departure %+.1f ppb" % ((prior - self.nu_acc) * 1e9) if abs(prior - self.nu_acc) > NU_DEPART else None)
        if why is not None:
            self.closures = [closure]; c0, win = prior, NU_WIN_WIDE
        else:
            self.closures = (self.closures + [closure])[-NU_HIST:]; c0, win = self.nu_acc, NU_WIN
        D = np.array([c[0] for c in self.closures]); L = np.array([c[1] for c in self.closures])
        grid = np.arange(c0 - win, c0 + win, 0.002e-9)
        cost = np.array([np.median(np.abs(tc.wrap(D - v * L))) for v in grid])
        if why is None:
            self.nu_acc = float(grid[np.argmin(cost)]); self.alias = None
        else:
            # WIDE with a reset history: nu is known only mod P/L (52 ppb at L = 300 s), so +-100 ppb holds ~4 equally good
            # aliases.  Take the near-minimum (within 1 ns of the best cost) NEAREST THE PRIOR (sd 2-3 ppb << 26 ppb half-spacing)
            ok = cost <= cost.min() + 1e-9
            self.nu_acc = float(grid[ok][np.argmin(np.abs(grid[ok] - prior))])
            self.alias = int(np.round((self.nu_acc - prior) / (P / L[-1])))   # 0 = the alias nearest the prior (Survey: log it)
        return self.nu_acc, len(D) < NU_MIN, ("wide: " + why) if why else "narrow"

    def _split_step(self, rec, nu_a, nu_b, split, anc):
        """Chain step for a pair with a COMMANDED move inside: M(s') = nu_a (s' - s_a) + (nu_b - nu_a) max(0, s' - s_e)
        + D ramp(s_c..s_e); closure and T_b exactly as tt6's but with M in place of nu*L."""
        a, b = rec["a"], rec["b"]; L = b["s"] - a["s"]
        sc = float(np.interp(split[0] - tc.T_REF, rec["th"], rec["sf"])); se = float(np.interp(split[1] - tc.T_REF, rec["th"], rec["sf"]))
        D = split[2]
        def M(sx):
            sx = np.asarray(sx, float)
            return nu_a * (sx - a["s"]) + (nu_b - nu_a) * np.maximum(0.0, sx - se) + D * np.clip((sx - sc) / max(se - sc, 1e-9), 0.0, 1.0)
        nb = False
        if a["iref"] in self.T: Ta = self.T[a["iref"]]
        else:
            nb = True; Ta = anc(a) if anc is not None else a["tau"] + P * np.round((a["th"] - a["tau"]) / P); self.T[a["iref"]] = Ta
        dy = b["y"] - a["y"]; w = float(tc.wrap(b["tau"] - a["tau"] - dy - M(b["s"])))
        if abs(w) > 1e-6:
            print(f"   {self.host}: split segment closure {w * 1e9:.0f} ns -- dropped", flush=True); self.T.pop(b["iref"], None)
            return "closure", Ta, w, nb, M, 0.5 * (sc + se)
        self.T[b["iref"]] = Ta + dy + float(M(b["s"])) + w
        return "ok", Ta, w, nb, M, 0.5 * (sc + se)

    def process(self, ta, tb, tnext=None):
        """Map the UHF stretch between ties ta and tb (tnext = the following tie, or None at the end), chain, anchor, write rows."""
        if not self.C: return 0
        ctx, bad = self._ctx()
        if ta in bad or tb in bad: self.T.pop(tb["iref"], None); return 0
        segs = tc.uhf_segments(ctx["n0"], ctx["mode"], self.drops)
        rec = None
        for a, b in segs:
            if ctx["n0"][a] > ta["iref"] and ctx["n0"][b] < tb["iref"]:
                rec = tc.map_segment(ctx, a, b); break
        if rec is None or not (rec["a"] and rec["b"]) or rec["a"]["iref"] != ta["iref"] or rec["b"]["iref"] != tb["iref"]:
            return 0
        # DROP RULE BOTH WAYS (Survey 11-09; NOT tt6, which only looks up to 60 s after a segment): a drop REPORTED anywhere from
        # tie a through the NEXT tie invalidates this pair (a loss before tie b's iref may be reported after it; reports lag),
        # and the chain breaks.  A whole-cell loss passes the wrapped closure, so nothing else would catch it.
        hi_ = (tnext["iref"] if tnext is not None else float("inf")) if DROP_FWD else rec["lo"]
        if any(ta["iref"] <= dn <= hi_ for dn in self.drops):
            print(f"   {self.host}: drop reported between tie {ta['iref']} and the next tie -- pair invalidated, chain broken", flush=True)
            self.T.pop(tb["iref"], None); self.T.pop(ta["iref"], None); return 0
        # prior: the PILOT slope fitted at each end (tt6's fa, fb) minus that end's tie eps -- tie-local, so dongle wander
        # inside the stretch cannot bias it (tt6 CHECK 2: eps_tie - eps_pilot = -nu to ~3 ppb sd)
        pa, pb = rec["eps_pilot_ends"]; qa, qb = pa - rec["a"]["eps_tie"], pb - rec["b"]["eps_tie"]
        t_a = float(np.interp(ta["iref"], ctx["n0"], ctx["th"])) + tc.T_REF; t_b = float(np.interp(tb["iref"], ctx["n0"], ctx["th"])) + tc.T_REF
        mode = self.mode.at(t_b); split = None; self.alias = None
        thr = self.depart_thr(); dq = qb - qa
        cmd = self.mode.command(t_a, t_b)
        if mode == "LOCKED" and cmd is None:
            self.dq = (self.dq + [dq])[-DEP_HIST:]                # after the threshold was taken: a pair never judges itself
        if abs(dq) > thr:
            # nu CHANGED INSIDE THE PAIR (Survey 11-09): map it only if EXPLAINED by a commanded move in bbgld's log, split at the
            # command (a-end nu before, b-end after, the commanded displacement between); unexplained -> report NOTHING
            if cmd is None:
                print(f"   {self.host}: end priors differ {dq * 1e9:+.1f} ppb (threshold {thr * 1e9:.1f}) with no commanded move -- pair not reported", flush=True)
                self.T.pop(tb["iref"], None); return 0
            split = cmd
        if split is None:
            prior = 0.5 * (qa + qb)
            closure = (rec["b"]["tau"] - rec["a"]["tau"] - (rec["b"]["y"] - rec["a"]["y"]), rec["b"]["s"] - rec["a"]["s"])
            nu, prov, nuwin = self.nu_now(prior, closure, mode)
            weak = abs(dq) > DEP_VALID                           # admitted above the validated range: reported, never resolving
            if weak: prov = True; nuwin += f"; dq {dq * 1e9:+.1f} ppb above the validated {DEP_VALID * 1e9:.0f}"
        else:
            weak = False
            nu, prov, nuwin = qb, True, f"split: commanded move {split[2] * 1e9:+.0f} ns"
            self.nu_acc = qb; self.closures = []
        A = {k: anchor_of(t, ctx) for k, t in (("a", ta), ("b", tb))}
        # ONLY A VALIDATED ANCHOR ACTS (places a new block's cell, breaks the chain on a jump).  An unvalidated one (today's
        # sdp0_rise_sample) is REPORTED only: the 11-08 replay put it at the epoch start (retune transient), +-0.5 s off.
        V = {k: (A[k] is not None and bool(A[k][3])) for k in A}
        anc = (lambda a_: a_["tau"] + P * np.round((A["a"][0] - a_["tau"]) / P)) if V["a"] else None
        if split is None:
            st, Ta, w, nb = tc.chain_step(self.T, rec, nu, self.host, anchor=anc)
        else:
            st, Ta, w, nb, M, s_mid = self._split_step(rec, qa, qb, split, anc)
        if nb: self.block += 1
        if st != "ok": return 0
        # cell check against the block's FIRST tie (its residual is the unknown constant c0 + anchor offset, mod P)
        res = {}; jump = False
        for k, t in (("a", ta), ("b", tb)):
            # NOT wrapped: the anchor is absolute to well under a cell, so a whole-cell chain slip must show as +-P here
            # (the first version wrapped it, and a 1-cell slip read 0 -- caught by selftest (b))
            if A[k] is not None and t["iref"] in self.T: res[k] = float(A[k][0] - self.T[t["iref"]])
        if nb and "a" in res and V["a"]: self.ref[self.block] = res["a"]
        if V["b"] and "b" in res and self.block in self.ref and abs(res["b"] - self.ref[self.block]) > JUMP:
            jump = True; self.T.pop(tb["iref"], None)             # a whole-cell slip the closure cannot see: break the chain
        if split is None:
            t_f = tc.field_times(rec, Ta, w, nu)
        else:   # piecewise: a-end nu before the command, the commanded displacement across it, b-end nu after
            a_, L_ = rec["a"], rec["b"]["s"] - rec["a"]["s"]
            # the closure goes in AS A STEP AT THE COMMAND, not spread along the pair (2026-11-13): what the split model gets
            # wrong is the move itself (its displacement, known from a 1 Hz log with the plant gain unapplied, and when the
            # rate changed), so that is where the misclosure belongs.  Spreading it tilted both halves (selftest k2: 5-7 ns
            # per field with a linear spread).  Each half then rides on its own end prior alone -- see the row's nu_provisional.
            t_f = Ta + (rec["sf"] - rec["xp"] - a_["y"]) + M(rec["sf"]) + (w * (rec["sf"] > s_mid) if SPLIT_CLOSURE_STEP else w * (rec["sf"] - a_["s"]) / L_)
        zf = (t_f + float(Fraction(int(tc.T_REF)) % TF_EXACT)) % TF   # PHC time of the field folded on TF (T_REF exact)
        z0 = self.zlast.get(self.block)
        zf = np.unwrap(zf * 2 * np.pi / TF) * TF / (2 * np.pi)
        if z0 is not None: zf += TF * np.round((z0 - zf[0]) / TF)
        self.zlast[self.block] = float(zf[-1])
        th = rec["th"]
        if split is not None:
            # fields DURING the commanded move are not reported: bbgld's log is 1 Hz, so the command's edges are known to ~0.5 s,
            # and inside a slew of rate r that misplaces a field by up to r x 0.5 s (1 us at 2 ppm; the 11-08 slew ran 16 ppm)
            out_ = (th + tc.T_REF >= split[0] - 1.0) & (th + tc.T_REF <= split[1] + 1.0)
            zf = zf[~out_]; th = th[~out_]
        # PATH-HOP gate from the physics (Survey 11-09): drop a field beyond HALF this station's measured peak separation from
        # the 61-s running median of 1-s medians; no separation known -> never fires.
        # DETRENDED first, as tt6's own field gate is: a centred running median sits on a linear drift mid-segment but lags it
        # by up to 30 s x the rate at the ends (one-sided window) -- 684 ns at FoB1's 22.8 ns/s, past a 516 ns threshold, which
        # made segment edges read as "hops" (caught by selftest k, 11-09)
        # a split pair is detrended in its two parts (before / after the command): one line across a commanded move leaves the
        # move in the residual and the gate would delete the pair (caught by selftest k)
        parts = [np.ones(th.size, bool)] if split is None else [th + tc.T_REF < split[0], th + tc.T_REF > split[1]]
        zr = np.zeros(zf.size)
        for pm in parts:
            if pm.sum() >= 2:
                cf = np.polyfit(th[pm] - th[pm][0], zf[pm], 1); zr[pm] = zf[pm] - np.polyval(cf, th[pm] - th[pm][0])
        sec = np.floor(th - th[0]).astype(int); ns_ = sec.max() + 1; m1 = np.full(ns_, np.nan)
        o = np.argsort(sec, kind="stable"); su = np.unique(sec)
        for k_, v_ in zip(su, np.split(zr[o], np.where(np.diff(sec[o]))[0] + 1)): m1[k_] = np.median(v_)
        base_ = np.array([np.nanmedian(m1[max(0, i - 30):i + 31]) for i in range(ns_)])
        dev = zr - base_[sec]
        keepf = (np.abs(dev) < 0.5 * self.hop_sep) if self.hop_sep else np.ones(dev.size, bool)   # beyond HALF the separation
        nhop = int((~keepf).sum()); hop_frac = nhop / max(1, keepf.size)
        zf = zf[keepf]; th = th[keepf]
        if self.keep_fields is not None and not jump: self.keep_fields.append((th + tc.T_REF, zf.copy(), split is not None))
        bins = np.floor((th + tc.T_REF) / INTERVAL_S).astype(np.int64)
        src = A["b"][2] if A["b"] is not None else "none"; validated = V["a"] and V["b"]
        claim = validated and self.block in self.ref and not jump
        eps = tb["eps_tie_ppm"]; fs_state = fsb_state(min(abs(ta["eps_tie_ppm"]), abs(eps)))
        resid = res.get("b"); margin_low = validated and resid is not None and self.block in self.ref and abs(resid - self.ref[self.block]) > MARGIN_S
        # A SPLIT ROW'S SIGMA (Survey's review, 11-13): each half rides on one end prior, so the row's sigma is widened in
        # quadrature by (that prior's sd) x (time to ITS OWN tie: tie a before the move, tie b after -- not the nearer one).  The prior's sd is the host's own: MAD-sd of dq / sqrt(2),
        # or NU_DEPART / 2 until DEP_MIN_N pairs are in.  The 3 ns of selftest k2 holds only for the synthetic's ~0.1 ppb priors.
        if split is not None:
            d_ = np.array(self.dq); sd_q = (1.4826 * float(np.median(np.abs(d_ - np.median(d_)))) / np.sqrt(2)) if len(self.dq) >= DEP_MIN_N else NU_DEPART / 2
        rows = []
        for bn in np.unique(bins):
            q = bins == bn; nq = int(q.sum())
            if nq < 20: continue
            sg = float(np.std(zf[q]) / np.sqrt(nq))
            if split is not None:   # the distance to the row's OWN tie: before the move it rides on tie a's prior, after it on tie b's
                tm_ = float(np.mean(th[q])) + tc.T_REF
                sg = float(np.hypot(sg, sd_q * ((tm_ - t_a) if tm_ < split[0] else (t_b - tm_))))
            rows.append({"t_mid_unix": f"{(bn + 0.5) * INTERVAL_S:.1f}", "host": self.host, "station": self.station,
                         # a cell_jump segment keeps its row (the record) but NOT its z: that z is wrong by whole cells
                         "z_ns": "" if jump else f"{np.mean(zf[q]) * 1e9:.3f}", "sigma_ns": "" if jump else f"{sg * 1e9:.3f}", "n_fields": nq, "n_hop_segment": nhop,
                         "hop_frac_segment": f"{hop_frac:.4f}", "hop_basis": self.hop_basis,
                         "tie_a_iref": ta["iref"], "tie_b_iref": tb["iref"], "chain_block": self.block, "nu_ppb": f"{nu * 1e9:.3f}",
                         "nu_provisional": int(prov), "nu_window": nuwin, "nu_alias": "" if self.alias is None else self.alias,
                         "cmd_split": "" if split is None else f"{split[0]:.0f}..{split[1]:.0f} {split[2] * 1e9:+.0f} ns", "exec_mode": mode, "closure_ns": f"{w * 1e9:.3f}", "anchor_src": src, "cell_claim": int(claim),
                         "cell_resid_ns": "" if resid is None else f"{resid * 1e9:.1f}", "cell_jump": int(jump),
                         "cell_margin_low": int(margin_low),
                         # a split pair never resolves: each half rides on one end prior alone (real priors: 2-4 ppb sd, so up to
                         # hundreds of ns by mid-pair at 300 s), with no closure of its own to check it
                         "resolving": int(claim and validated and not margin_low and fs_state != "slowbeat" and split is None and not weak),
                         "eps_tie_ppm": f"{eps:.4f}", "fsb_pred_hz": f"{28.8e6 * abs(eps) * 1e-6:.3f}", "fsb_state": fs_state,
                         "segment": os.path.basename(self.d.rstrip("/")), "dq_ppb": f"{dq * 1e9:.2f}", "dq_thr_ppb": f"{thr * 1e9:.2f}"})
        new = not os.path.exists(self.out)
        if not new and not getattr(self, "_schema_ok", False):
            # never append rows under another version's header (columns were added 2026-11-13): refuse loudly, name the fix
            with open(self.out) as fh:
                hdr = next((l for l in fh if not l.startswith("#")), "").strip()
            if hdr and hdr != ",".join(COLS):
                raise SystemExit(f"pn511c: {self.out} has a different column header (an older version's file); pass a new --out")
            self._schema_ok = True
        with open(self.out, "a", newline="") as fh:
            wcsv = csv.DictWriter(fh, COLS)
            if new:
                fh.write(f"# pn511c path-hop gate basis: {self.hop_basis}\n")
                wcsv.writeheader()
            wcsv.writerows(rows)
        return len(rows)


class ModeSource:
    """bbgld's executive mode at a past instant, causally, from its EXTINT log (t_unix col 0, exec_mode col 7).  Follows the
    newest extint-*.csv in a directory, or one fixed file (replay).  Unknown -> "UNKNOWN", which the nu rule treats as not
    LOCKED (wide)."""
    def __init__(self, path=None):
        self.path = path; self.file = None; self.off = 0; self.last = (None, "UNKNOWN"); self.rows = []   # (t, applied|None, mode)
    def _target(self):
        if not self.path: return None
        if os.path.isdir(self.path):
            c = sorted(glob.glob(os.path.join(self.path, "extint-*.csv")))
            return c[-1] if c else None
        return self.path
    def at(self, t):
        f = self._target()
        if f is None: return "UNKNOWN"
        if f != self.file: self.file = f; self.off = 0
        with open(f, "rb") as fh:
            fh.seek(self.off)
            while True:
                p = fh.tell(); l = fh.readline()
                if not l or not l.endswith(b"\n"): self.off = p; break
                if l.startswith(b"#"): continue
                a = l.split(b",")
                try: tt = float(a[0]); md = a[7].decode().strip()
                except (ValueError, IndexError): continue
                if tt > t: self.off = p; break
                self.last = (tt, md)
                try: ap = float(a[4])
                except (ValueError, IndexError): ap = None
                self.rows.append((tt, ap, md))
        self.rows = [r for r in self.rows if r[0] > t - 1800]
        return self.last[1] if self.last[0] is not None and t - self.last[0] < 30 else "UNKNOWN"
    def command(self, t0, t1):
        """A COMMANDED PHC move in [t0, t1] from bbgld's EXTINT log: rows in a slewing/acquiring mode, or an applied frequency
        more than CMD_PPB from the window's LOCKED median.  Returns (t_cmd_start, t_cmd_end, displacement_s) or None.  The
        displacement integrates (applied - LOCKED median) over the flagged rows (1 Hz) [D: PLANT_GAIN ~0.9945 not applied]."""
        self.at(t1)
        R = [r for r in self.rows if t0 <= r[0] <= t1]
        lk = [r[1] for r in R if r[2] == "LOCKED" and r[1] is not None]
        if not R: return None
        ref = float(np.median(lk)) if lk else None
        fl = [r for r in R if r[2] in CMD_MODES or (ref is not None and r[1] is not None and abs(r[1] - ref) > CMD_PPB)]
        if not fl: return None
        disp = sum((r[1] - ref) * 1e-9 for r in fl if r[1] is not None and ref is not None)
        return fl[0][0], fl[-1][0] + 1.0, disp


def newest_segment(base, host):
    """The newest contobs segment directory that HAS its meta.json.  A directory without one is not a segment yet (contobs
    has not started writing) or is an empty leftover: 2026-11-11 MadHat, after the followed segment was archived, the only
    other directory was an empty one and the reducer crashed on its missing meta.json."""
    c = [d for d in glob.glob(os.path.join(os.path.expanduser(base), f"{host}-*-ch*-*")) if os.path.isfile(os.path.join(d, "meta.json"))]
    c.sort(key=os.path.getmtime)
    return c[-1] if c else None


def main():
    ap = argparse.ArgumentParser(description="continuous-arm step 1 reducer (file-only, read-only on hardware)")
    ap.add_argument("--host"); ap.add_argument("--base", default="~/contobs/standing")
    ap.add_argument("--out", default=None, help="default ~/pn511c/<host>-pn511c-obs.csv (non-root; /var/lib/bbgld is root-owned)")
    ap.add_argument("--seg")
    ap.add_argument("--from-start", action="store_true", help="replay a whole segment (offline), not from its newest tie")
    ap.add_argument("--once", action="store_true"); ap.add_argument("--poll-s", type=float, default=10.0)
    ap.add_argument("--extint", default="/var/lib/bbgld", help="bbgld's EXTINT log dir (newest extint-*.csv) or one file: exec_mode for the nu window")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.host: ap.error("--host is required")
    if a.out is None: a.out = os.path.expanduser(f"~/pn511c/{a.host}-pn511c-obs.csv")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    seg = a.seg or newest_segment(a.base, a.host); r = None; cur = None
    while True:
        seg = a.seg or newest_segment(a.base, a.host)
        if seg and seg != cur:                                    # a rollover: new segment, new chain
            try:
                r = Reducer(a.host, seg, a.out, extint=a.extint)
                if not a.from_start: r.start_at_latest_tie()
                else: r._events([])
            except (FileNotFoundError, NotADirectoryError) as e:   # vanished between the scan and the open: wait, never crash
                print(f"pn511c: segment {os.path.basename(seg)} not readable ({e.__class__.__name__}); waiting", flush=True)
                r = None; cur = None; time.sleep(a.poll_s); continue
            cur = seg; print(f"pn511c: following {os.path.basename(seg)}", flush=True)
        try:
            n = r.poll() if r else 0
        except (FileNotFoundError, NotADirectoryError) as e:       # the followed segment was archived away mid-read
            print(f"pn511c: segment {os.path.basename(cur or '')} gone ({e.__class__.__name__}); waiting for the next", flush=True)
            r = None; cur = None; n = 0
        if a.once and r: n += r.flush()
        if n: print(f"pn511c: {n} rows", flush=True)
        if a.once: return
        time.sleep(a.poll_s)


# ---------------------------------------------------------------- selftest: a synthetic contobs segment with known truth
def _synth(d, ed0=0.10e-6, ed1=0.15e-6, nu=48.8e-9, p0=0.123456e-3, nuhf=4, nepochs=4, uhf_s=60.0, drop=None, slip32=None,
           rise_off_samp=0, host_off=0.0, edge=True, nu_step=None, modes=None, hop_frac=0.0, wander_ns=0.0, slew=None, field_ref="phc"):
    """Write a contobs-format segment.  Dongle carrier-time c(n') = s' / (1 + ed(s')), ed drifting ed0 -> ed0+ed1 (so the
    pilot carry matters); PHC = c (1 + nu) + p0; fields at PHC k*TF + phi0 (so the truth z is constant).  Retunes lose 2 samples each (counted).
    drop=(n_at, nsamp, reported); slip32=n_at (lose 32 samples unreported).  Returns the truth function PHC(n')."""
    import contobs as CO
    FS = CO.FS; CH = CO.CHUNK; T0 = 1794200000.0
    os.makedirs(d, exist_ok=True)
    plan = []                                                   # ("hf"|"uhf", nchunks)
    per_uhf = int(round(uhf_s * FS / CH))
    for k in range(nepochs): plan += [("hf", nuhf), ("uhf", per_uhf)]
    plan += [("hf", nuhf)]
    tot = sum(n for _, n in plan) * CH
    # recorded sample index n -> "true" sample index s' (losses before it)
    losses = []                                                 # (recorded index, nlost)
    n_ = 0; trans = []
    for kind, n in plan:
        if n_ > 0: trans.append(n_); losses.append((n_, 2))
        n_ += n * CH
    if drop: losses.append((drop[0], drop[1]))
    if slip32: losses.append((slip32, 32))
    losses.sort()
    def sp(n):
        n = np.asarray(n, float); s = n.copy()
        for at, k in losses: s = s + np.where(n >= at, k, 0)
        return s
    # dongle scale error: ed0 plus a smooth 5 s bump of ed1 in the MIDDLE of each UHF stretch (flat at the ends, where tt6
    # fits the pilot and extrapolates it to the ties), so only the pilot carry recovers the middle; carrier time is the
    # INTEGRAL of the rate on a 1024-sample grid (no s*ed' artefact)
    mids = []; n_ = 0
    for kind, n in plan:
        if kind == "uhf": mids.append((n_ + n * CH / 2) / FS)
        n_ += n * CH
    G = np.arange(0, tot + 8 * CH, 1024.0)
    edg = ed0 + ed1 * sum(np.exp(-((G / FS - tm) / 5.0) ** 2) for tm in mids)
    cg = np.r_[0.0, np.cumsum(1.0 / (FS * (1 + edg[:-1])) * 1024.0)]
    cfun = lambda s: np.interp(s, G, cg)
    if slew is not None:   # a COMMANDED move: displacement D ramped over carrier [c0, c1] (frequency offset D/(c1-c0)), then dnu
        c0s, c1s, Ds, dnus = slew
        phc = lambda n: (lambda c: c * (1 + nu) + p0 + Ds * np.clip((c - c0s) / (c1s - c0s), 0, 1) + dnus * np.maximum(0.0, c - c1s))(cfun(sp(n)))
        nu_at = lambda c: nu + (Ds / (c1s - c0s) if c0s < c < c1s else 0.0) + (dnus if c > c1s else 0.0)
    elif nu_step is None:
        phc = lambda n: cfun(sp(n)) * (1 + nu) + p0
        nu_at = lambda c: nu
    else:   # a PHC frequency step of dnu at carrier time c_at (put it at a tie, so each stretch has one nu)
        c_at, dnu = nu_step
        phc = lambda n: (lambda c: c * (1 + nu) + p0 + dnu * np.maximum(0.0, c - c_at))(cfun(sp(n)))
        nu_at = lambda c: nu + (dnu if c > c_at else 0.0)
    nom = 584309440.559
    # chunks + pilot
    rows = []; pil = []; n_ = 0; i = 0
    per = CH // CO.DEC // CO.DEC2
    for kind, n in plan:
        for _ in range(n):
            j = np.arange(per); gcen = i * CH + (j + 0.5) * CO.DEC * CO.DEC2
            xp = sp(gcen) / FS - cfun(sp(gcen))                  # dongle time minus carrier time
            pil.append(np.exp(-1j * 2 * np.pi * nom * xp).astype(np.complex64))
            rows.append({"n0": i * CH, "t": T0 + host_off + phc(i * CH) - p0, "mode": kind, "nco_acc": 0, "nco_step": 0})
            i += 1
    np.concatenate(pil).tofile(d + "/pilot500.c64")
    with open(d + "/chunks.jsonl", "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    with open(d + "/events.jsonl", "w") as f:
        for at in trans: f.write(json.dumps({"ev": "transition", "to": "x", "lo": at - CH, "hi": at}) + "\n")
        if drop and drop[2]: f.write(json.dumps({"ev": "drop", "n0": int((drop[3] if len(drop) > 3 else drop[0]) // CH * CH)}) + "\n")
    # fields: carrier times k*TF + phi0 -> recorded index by inverting sp(c^-1); UHF only
    rng = np.random.default_rng(1); F = []
    n_ = 0
    for kind, n in plan:
        if kind == "uhf":
            lo, hi = n_, n_ + n * CH
            # fields at fixed PHC phase (truth constant per interval), or -- for a commanded PHC move -- at fixed CARRIER phase,
            # as a real station's are: a PHC slew must not drag the station's fields against its own carrier
            nn = np.arange(lo, hi, 64.0); cc = phc(nn) if field_ref == "phc" else cfun(sp(nn))
            ks = np.arange(np.ceil(cc[0] / TF), np.floor(cc[-1] / TF)); g = np.interp(ks * TF + 0.37e-3, cc, nn)
            g = g + rng.normal(0, 0.001, g.size)                   # 0.5 ns per field: keeps the gate MAD > 0, far under 1 ns
            if wander_ns:   # a slow, continuous echo wander (FoB0-like): REAL displacement of the measured field time, kept in truth
                g = g + wander_ns * 1e-9 * FS * np.sin(2 * np.pi * (g / FS) / 120.0)
            hop = np.zeros(g.size, bool)
            if hop_frac:   # an EPISODIC second path at +1.031 us: one burst of hop_frac of the stretch, long enough (~1 s+) to drag
                           # tt6's 41-field running median with it (as the real FoB1 hops evidently do), mid-stretch
                nb_ = int(hop_frac * g.size); i0 = g.size // 2; hop[i0:i0 + nb_] = True
                g = g + np.where(hop, 1.031e-6 * FS, 0.0)
            for x, hp in zip(g, hop): F.append({"g": float(x), "s": 20.0, "j0": int(x), **({"hop": 1} if hp else {})})
        n_ += n * CH
    with open(d + "/fields.jsonl", "w") as f:
        for r in F: f.write(json.dumps(r) + "\n")
    # ties: at each hf epoch's middle
    T = []; n_ = 0
    for kind, n in plan:
        if kind == "hf":
            iref = n_ + n * CH // 2; s_ = sp(iref); tphc = phc(iref)
            sec = np.floor(tphc + (T0 % 1)); n_r = np.interp(sec - (T0 % 1), phc(np.arange(n_ - 3 * FS, n_ + 3 * FS, 16.0)), np.arange(n_ - 3 * FS, n_ + 3 * FS, 16.0))
            T.append({"n0": n_, "nch": n, "iref": int(iref), "tau_ns": float((tphc % P) * 1e9), "rms_rad": 0.01, "chunk_dev_ns": [0, 0, 0, 0],
                      "eps_tie_ppm": float((1.0 / (FS * (cfun(s_ + 1e4) - cfun(s_ - 1e4)) / 2e4 * (1 + nu_at(cfun(s_)))) - 1) * 1e6), "snr_med_db": 50.0,
                      "sdp0_rise_sample": int(round(n_r)) + rise_off_samp,
                      **({"sdp0_edge": {"sample": int(round(n_r)) + rise_off_samp, "sigma_s": 0.5 / FS, "validated": True}} if edge else {})})
        n_ += n * CH
    with open(d + "/ties.jsonl", "w") as f:
        for r in T: f.write(json.dumps(r) + "\n")
    if modes is not None:   # a bbgld EXTINT log: t_unix,...,exec_mode (col 7), 1 Hz; modes(t_rel) -> mode string
        with open(d + "/extint.csv", "w") as f:
            f.write("# t_unix,phase_ns,accest_ns,ok,applied_ppb,innov_ns,innov_sigma_ns,exec_mode\n")
            for k in range(int(tot / FS) + 10):
                ap = 28664.0 + (Ds / (c1s - c0s) * 1e9 if (slew is not None and c0s < k < c1s) else 0.0)
                md = "ACQUIRING" if (slew is not None and c0s < k < c1s) else modes(k)
                f.write(f"{T0 + k:.3f},0,80,1,{ap:.2f},0,0,{md}\n")
    meta = {"FS": FS, "CHUNK": CH, "DEC": CO.DEC, "chan": 33, "pilot_nominal_hz": nom, "pilot_mix_hz": 0.0, "pilot_mix_nominal_hz": 0.0}
    json.dump(meta, open(d + "/meta.json", "w"))
    return phc, T0


def _run(d, out, host="SynthHat"):
    ext = d + "/extint.csv" if os.path.exists(d + "/extint.csv") else None
    r = Reducer(host, d, out, extint=ext); r._events([]); r.poll(); r.flush()
    if not os.path.exists(out): return []
    return list(csv.DictReader(l for l in open(out) if not l.startswith("#")))


def _truth_rows(d, phc, T0):
    """Truth per 30 s interval, same binning: mean of (PHC time of each kept-UHF field) folded like the reducer."""
    F = [json.loads(l) for l in open(d + "/fields.jsonl")]; F = [f for f in F if not f.get("hop")]   # truth: the direct path only
    C = [json.loads(l) for l in open(d + "/chunks.jsonl")]
    g = np.array([f["g"] for f in F]); n0 = np.array([c["n0"] for c in C]); th = np.array([c["t"] for c in C])
    tp = phc(g) + (T0 - tc.T_REF)                                   # PHC time relative to T_REF
    return g, tp, np.interp(g, n0, th)


def _cases(base):
    """Each selftest case as a function that ASSERTS; the mutant runner re-runs one with its rule removed and expects a failure.

    TRUTH COMPARISON COVERAGE (98 %).  A row is compared with the truth only if it holds >= 98 % of the fields in its 30 s bin,
    so a segment boundary inside a bin cannot compare different field sets.  The number is set from CLEAN-SEGMENT coverage
    MEASURED 2026-11-09: interior rows (not a pair's first or last bin) of the synthetic case (a) hold 99.19-99.64 % of
    their bin.  It is a SELFTEST rule only -- pn511c applies no coverage filter to real output.  For the record, the
    11-08 replays' interior rows hold: MadHat median 99.52 %, p5 96.85 % (90 % of rows >= 98 %); NewHat median 89.91 %,
    p5 64.08 % (19 % >= 98 %): FoB1 loses ~10 % of fields to tt6's field gate, the path-hop gate and far/relock flags.

    SPLIT PAIR (a commanded move inside a pair): test (k) checks the CHAINED TIE TIMES after the move against truth, and
    (k2), added 2026-11-13, checks every reported field of the split pair against truth (see k2 for the numbers and why
    the bound is 3 ns, not 1).  A split row is always nu_provisional and never resolving."""
    CH = 1048576
    def case(name, host="SynthHat", **kw):
        d = os.path.join(base, name); phc, T0 = _synth(d, **kw); out = os.path.join(base, name + ".csv")
        if os.path.exists(out): os.remove(out)
        return d, phc, T0, _run(d, out, host)
    def zerr_rows(d, phc, T0, rows):
        """Per row (aligned with rows): z error against truth, NaN where the row is not compared (blank z, a near-empty bin,
        or a partial bin -- a segment boundary inside it averages different fields than the truth's bin, which matters
        once the truth varies within a bin, as in j2's wander)."""
        g, tp, th = _truth_rows(d, phc, T0)
        zt = (tp + float(Fraction(int(tc.T_REF)) % TF_EXACT)) % TF
        out_ = np.full(len(rows), np.nan)
        for i, r in enumerate(rows):
            if r["z_ns"] == "": continue
            q = np.floor(th / INTERVAL_S) == np.floor(float(r["t_mid_unix"]) / INTERVAL_S)
            if q.sum() < 20 or int(r["n_fields"]) < 0.98 * q.sum(): continue
            e = float(r["z_ns"]) * 1e-9 - np.mean(zt[q]); out_[i] = (e + TF / 2) % TF - TF / 2
        return out_
    def zerr(d, phc, T0, rows):
        e = zerr_rows(d, phc, T0, rows); e = e[np.isfinite(e)]
        return e if e.size else np.array([np.inf])
    def zerr_rel(d, phc, T0, rows):
        """For runs with NO validated anchor (no cell claim): z is absolute only up to a whole number of cells per chain block
        (tt6's host-time anchor), so remove the block's whole-cell offset -- a cell slip INSIDE a block still shows as k*P."""
        e = zerr_rows(d, phc, T0, rows); blk = np.array([int(r["chain_block"]) for r in rows]); out_ = []
        for b in np.unique(blk):      # remove ONLY the block's whole-cell offset (the one thing a host-time anchor leaves arbitrary)
            q = (blk == b) & np.isfinite(e)
            if q.any(): out_ += list(e[q] - P * np.round(np.median(e[q]) / P))
        return np.array(out_) if out_ else np.array([np.inf])
    out = {}
    def a():   # known truth to < 1 ns, the dongle wandering mid-stretch (only the pilot carry recovers it)
        d, phc, T0, rows = case("a"); e = zerr(d, phc, T0, rows); out["a"] = (len(rows), float(np.abs(e).max() * 1e9))
        assert len(rows) >= 6 and np.abs(e).max() < 1e-9, out["a"]
        assert all(r["anchor_src"] == "sdp0_edge" and r["cell_claim"] == "1" for r in rows)
    def b():   # an UNREPORTED 32-sample (one-cell) loss in the HF epoch just after tie 2's iref: the field gate cannot see it, the
               # wrapped closure cannot see it; only the anchor can.  No row may carry the wrong cell.
        d, phc, T0, rows = case("b", slip32=124 * CH + 1000); e = zerr(d, phc, T0, rows)
        out["b"] = (sum(r["cell_jump"] == "1" for r in rows), float(np.abs(e).max() * 1e9))
        assert out["b"][0] >= 1 and all(r["z_ns"] == "" for r in rows if r["cell_jump"] == "1") and np.abs(e).max() < 1e-9, out["b"]
    def c():   # a REPORTED 3-cell drop in the HF epoch just after tie 3's iref (no fields there, so the field gate cannot see
               # it; the wrapped closure cannot either): the chain breaks and a new block starts from its own anchor
        d, phc, T0, rows = case("c", drop=(245 * CH + 500, 96, True)); blocks = sorted({int(r["chain_block"]) for r in rows})
        e = zerr(d, phc, T0, rows); out["c"] = (blocks, float(np.abs(e).max() * 1e9))
        assert len(blocks) >= 2 and np.abs(e).max() < 1e-9, out["c"]
    def dd():  # bounded-slice pilot_phase == full-file pilot_phase on the overlap (per-stretch re-anchored)
        d = os.path.join(base, "a/")
        if not os.path.exists(d + "meta.json"): _synth(d)
        C = [json.loads(l) for l in open(d + "chunks.jsonl")]
        gF, pF = pilot_phase(np.fromfile(d + "pilot500.c64", np.complex64), C, CH)
        gS, pS = pilot_slice(d, C[130:240], CH); lo, hi = 131 * CH, 238 * CH
        kF = (gF >= lo) & (gF < hi); kS = (gS >= lo) & (gS < hi)
        same = kF.sum() == kS.sum() and kF.sum() > 0 and np.array_equal(gF[kF], gS[kS])
        x = (pF[kF] - pF[kF][0]) - (pS[kS] - pS[kS][0]) if same else np.array([np.inf]); out["d"] = float(np.abs(x).max())
        assert same and out["d"] < 1e-7, out["d"]      # float64 cumulative-unwrap rounding: 1e-7 rad = 2.7e-17 s of pilot time
    def e():   # the anchor picks the right cell with the rise +-3 us (6 samples) off, while host time is 7.0071 ms off
        for off in (6, -6):
            d, phc, T0, rows = case(f"e{off}", rise_off_samp=off, host_off=0.0070071)
            x = zerr(d, phc, T0, rows); out[f"e{off}"] = float(np.abs(x).max() * 1e9)
            assert np.abs(x).max() < 1e-9, (off, out)
    def f():   # rise = -1 -> anchor "none", no cell claim, never resolving
        d, phc, T0, rows = case("f", edge=False); T = [json.loads(l) for l in open(d + "/ties.jsonl")]
        with open(d + "/ties.jsonl", "w") as fh:
            for t in T: fh.write(json.dumps(dict(t, sdp0_rise_sample=-1)) + "\n")
        o = os.path.join(base, "f.csv"); os.remove(o); rows = _run(d, o)
        assert rows and all(r["anchor_src"] == "none" and r["cell_claim"] == "0" and r["resolving"] == "0" for r in rows)
        assert fsb_state(0.152) == "crowded" and fsb_state(3.19) == "separated" and fsb_state(0.03) == "alarm" and fsb_state(0.01) == "slowbeat"
    def gg():  # an UNVALIDATED anchor (rise only, 0.4 s off like the real epoch-start rise) is reported, never acts: no cell
               # claim, no chain break, z still emitted from tt6's host-time chain
        d, phc, T0, rows = case("g", edge=False, rise_off_samp=819200)
        assert rows and all(r["anchor_src"].startswith("sdp0_rise_sample") and r["cell_claim"] == "0" and r["cell_jump"] == "0"
                            and r["resolving"] == "0" and r["z_ns"] != "" for r in rows), [(r["anchor_src"], r["cell_jump"]) for r in rows]
        out["g"] = (len(rows), len({r["chain_block"] for r in rows}))
        assert out["g"][1] == 1, out["g"]
    def h():   # a +60 ppb PHC frequency step at tie 3 (300 s stretches), bbgld LOCKED throughout: the prior departs from the
               # last accepted nu, the window goes WIDE with the history reset, and no cell slips; a HOLDOVER log forces wide too
        CHL = 1048576; per = int(round(300.0 * 2048000 / CHL))
        t3 = (4 + per + 4 + per + 2) * CHL / 2048000.0
        d, phc, T0, rows = case("h", uhf_s=300.0, nepochs=6, nu_step=(t3, 60e-9), modes=lambda k: "LOCKED", edge=False)
        x = zerr_rel(d, phc, T0, rows); out["h"] = (sorted({r["nu_window"] for r in rows}), float(np.abs(x).max() * 1e9))
        assert any(r["nu_window"].startswith("wide: departure") for r in rows) and np.abs(x).max() < 1e-9, out["h"]
        d, phc, T0, rows = case("h2", modes=lambda k: "HOLDOVER", edge=False)
        assert rows and all(r["nu_window"] == "wide: mode HOLDOVER" or r["nu_window"] == "wide: first" for r in rows), {r["nu_window"] for r in rows}
    def i():   # a 3-cell loss in the epoch just BEFORE tie 3's iref, REPORTED 62 s after the stretch ended (past tt6's 60 s rule,
               # before tie 4): the pair (2, 3) must be invalidated by the forward drop rule
        d, phc, T0, rows = case("i", drop=(243 * CH + 100, 96, True, 362 * CH), edge=False)
        x = zerr_rel(d, phc, T0, rows); out["i"] = (sorted({int(r["chain_block"]) for r in rows}), float(np.abs(x).max() * 1e9))
        t2 = str(json.loads(open(d + "/ties.jsonl").readlines()[1])["iref"])
        assert np.abs(x).max() < 1e-9, out["i"]
        # the rule's OWN observable: the pair (2, 3) is invalidated.  (Its z would still be right without the rule -- tt6's
        # drop_after plus the segment split at the report kill the pair that would USE the bad tie -- so this rule is
        # defence in depth, and its mutant fires on this assertion, not on a z error.)
        assert not any(r["tie_a_iref"] == t2 for r in rows), "pair (2, 3) not invalidated"
    def j():   # an episodic 2 % second path at +1.031 us, the station's measured separation: the half-separation gate removes it
        d, phc, T0, rows = case("j", hop_frac=0.02)
        x = zerr(d, phc, T0, rows); fr = np.mean([float(r["hop_frac_segment"]) for r in rows])
        out["j"] = (float(np.abs(x).max() * 1e9), fr, rows[0]["hop_basis"])
        frs = [float(r["hop_frac_segment"]) for r in rows]; out["j"] = (out["j"][0], float(np.max(frs)), out["j"][2])
        assert np.abs(x).max() < 1e-9 and 0.01 < np.max(frs) < 0.05, out["j"]
    def j2():  # a station with NO discrete separation (MadHat-like) and a slow 200 ns echo wander: the gate never fires and the
               # wander stays IN z (a bias for sigma inflation later, never deleted)
        d, phc, T0, rows = case("j2", host="SynthNoSep", wander_ns=200.0)
        x = zerr(d, phc, T0, rows); out["j2"] = (float(np.abs(x).max() * 1e9), sum(int(r["n_hop_segment"]) for r in rows), rows[0]["hop_basis"])
        assert out["j2"][1] == 0 and np.abs(x).max() < 1e-9, out["j2"]
    def k():   # a COMMANDED slew (+20 us over 10 s, bbgld's log ACQUIRING with the applied offset) inside a pair, then a +30 ppb
               # rate change: explained, so the pair is SPLIT at the command.  Checked on the CHAIN (the split model's job): the
               # chained PHC time at every tie after the slew matches truth to < 1 ns, and the split pair still reports its fields.
               # (Fields are carrier-locked here, as a real station's are, so the truth drifts ~79 ns/s inside a 30 s bin and a
               # bin-mean comparison would test coverage, not the model.)
        CHL = 1048576; c0 = (4 + 117 + 4 + 40) * CHL / 2048000.0
        d = os.path.join(base, "k"); phc, T0 = _synth(d, slew=(c0, c0 + 10.0, 20e-6, 30e-9), modes=lambda kk: "LOCKED", field_ref="carrier")
        o = os.path.join(base, "k.csv")
        r_ = Reducer("SynthHat", d, o, extint=d + "/extint.csv"); r_.keep_fields = []; r_._events([]); r_.poll(); r_.flush()
        rows = list(csv.DictReader(l for l in open(o) if not l.startswith("#")))
        sp_ = [r for r in rows if r["cmd_split"]]
        T = [json.loads(l) for l in open(d + "/ties.jsonl")]
        te = [float((r_.T[t["iref"]] - phc(t["iref"])) * 1e9) for t in T[2:] if t["iref"] in r_.T]
        out["k"] = (len(sp_), sp_[0]["cmd_split"] if sp_ else None, max(abs(v) for v in te) if te else np.inf,
                    sum(int(r["n_fields"]) for r in sp_))
        assert sp_ and te and max(abs(v) for v in te) < 1.0 and out["k"][3] > 1000, out["k"]
        # SPLIT PAIR'S z AGAINST TRUTH, PER FIELD (2026-11-13; this was the UNTESTED PATH).  MEASURED here: 1.7 ns before the
        # move and 2.3 ns after (5.1 / 7.0 ns with the closure spread linearly, which is what this test caught).  Not the
        # ~1 ns first asked for: each half of a split pair rides on its end prior alone, and plain pairs here already carry
        # a +-0.9 ns ramp per field.  The bound asserted is 3 ns, on a synthetic whose priors are good to ~0.1 ppb.  The truth moves inside a 30 s bin
        # here (the PHC slews 20 us; the fields are carrier-locked), so bin means cannot be compared unless they hold the same
        # fields.  Instead every field the reducer reported for the split pair (keep_fields hook) is matched to the truth's
        # field by host time and compared one to one, before AND after the move.
        g_, tp_, th_ = _truth_rows(d, phc, T0); zt = (tp_ + float(Fraction(int(tc.T_REF)) % TF_EXACT)) % TF
        s0, s1 = (float(x) for x in sp_[0]["cmd_split"].split()[0].split(".."))
        kf = [x for x in r_.keep_fields if x[2]]; assert len(kf) == 1, len(kf)
        tk, zk = kf[0][0], kf[0][1]; ix = np.clip(np.searchsorted(th_, tk), 1, th_.size - 1); ix = np.where(np.abs(th_[ix - 1] - tk) < np.abs(th_[ix] - tk), ix - 1, ix)
        assert np.abs(th_[ix] - tk).max() < 1e-4, np.abs(th_[ix] - tk).max()          # every reported field found in the truth
        e_ = zk - zt[ix]; e_ = ((e_ + TF / 2) % TF - TF / 2) * 1e9
        bef, aft = e_[tk < s0], e_[tk > s1]
        out["k2"] = (int(bef.size), int(aft.size), float(np.abs(bef).max()) if bef.size else np.inf, float(np.abs(aft).max()) if aft.size else np.inf,
                     int(((tk >= s0 - 1.0) & (tk <= s1 + 1.0)).sum()))
        assert bef.size > 300 and aft.size > 300 and out["k2"][2] < 3.0 and out["k2"][3] < 3.0 and out["k2"][4] == 0, out["k2"]
        assert all(r["resolving"] == "0" and r["nu_provisional"] == "1" for r in sp_), "a split row claims to resolve"
        # each split row's sigma holds at least (prior sd) x (time to its own tie); the prior sd is NU_DEPART / 2 here (no history)
        ta_, tb_ = (r_.T[int(sp_[0][k_])] + tc.T_REF for k_ in ("tie_a_iref", "tie_b_iref"))
        need = [NU_DEPART / 2 * ((float(r["t_mid_unix"]) - ta_) if float(r["t_mid_unix"]) < s0 else (tb_ - float(r["t_mid_unix"]))) * 1e9 for r in sp_]; ss_ = [float(r["sigma_ns"]) for r in sp_]
        pl_ = [float(r["sigma_ns"]) for r in rows if not r["cmd_split"] and r["sigma_ns"]]
        out["k3"] = (float(np.median(pl_)), min(ss_), max(ss_))
        assert all(s_ >= 0.7 * n_ for s_, n_ in zip(ss_, need)) and max(ss_) > 3 * np.median(pl_), (out["k3"], need)
    def l():   # an UNEXPLAINED +30 ppb change mid-pair (no command in the log): that pair reports NOTHING
        CHL = 1048576; cm = (4 + 117 + 4 + 60) * CHL / 2048000.0
        d, phc, T0, rows = case("l", nu_step=(cm, 30e-9), modes=lambda kk: "LOCKED", edge=False)
        t2 = str(json.loads(open(d + "/ties.jsonl").readlines()[1])["iref"])
        out["l"] = (len(rows), sum(r["tie_a_iref"] == t2 for r in rows))
        assert rows and out["l"][1] == 0, out["l"]
    def n_():  # the unexplained-change threshold follows the host's own scatter, causally, between its floor and its cap
        class R_: depart_thr = Reducer.depart_thr
        rng = np.random.default_rng(7); r_ = R_(); got = {}
        for name, sd, n in (("few", 3.8e-9, DEP_MIN_N - 1), ("quiet", 1.7e-9, 100), ("noisy", 3.8e-9, 100), ("wild", 40e-9, 100)):
            r_.dq = list(rng.normal(0, sd, n)); got[name] = r_.depart_thr() * 1e9
        r_.dq = list(rng.normal(0, 3.8e-9, 99)) + [30e-9]; got["outlier"] = r_.depart_thr() * 1e9   # one real change in the history
        out["n"] = got
        assert got["few"] == NU_DEPART * 1e9 and got["quiet"] == NU_DEPART * 1e9, got          # floor: too few pairs, or a quiet host
        assert 6.0 < got["noisy"] < 9.5 and abs(got["outlier"] - got["noisy"]) < 1.0, got         # ~2 x 3.8 ppb; MAD ignores the outlier
        assert got["wild"] == DEP_MAX * 1e9 < 30.0, got                                           # cap: a 30 ppb change is still refused
        # a different header in the output file is refused, never appended to
        d, phc, T0, rows = case("n_schema"); o = os.path.join(base, "n_schema.csv")
        txt = open(o).read().replace(",dq_thr_ppb", ",other_col", 1); open(o, "w").write(txt)
        r2 = Reducer("SynthHat", d, o, extint=None); r2._events([])
        try: r2.poll(); r2.flush(); refused = False
        except SystemExit: refused = True
        assert refused, "an older-schema output file was appended to"
    def n2():  # a +10 ppb unexplained change mid-pair on a host whose history puts the threshold at ~12 ppb: the pair is ADMITTED
               # (below the threshold) but above the validated 8 ppb, so its rows are provisional and never resolving, while
               # the other pairs of the same run do resolve (a validated anchor is present)
        CHL = 1048576; cm = (4 + 117 + 4 + 60) * CHL / 2048000.0
        d = os.path.join(base, "n2"); phc, T0 = _synth(d, nu_step=(cm, 10e-9), modes=lambda kk: "LOCKED")
        o = os.path.join(base, "n2.csv"); r_ = Reducer("SynthHat", d, o, extint=d + "/extint.csv")
        r_.dq = list(np.random.default_rng(3).normal(0, 6e-9, 100)); thr0 = r_.depart_thr() * 1e9
        r_._events([]); r_.poll(); r_.flush()
        rows = list(csv.DictReader(l for l in open(o) if not l.startswith("#")))
        t2 = str(json.loads(open(d + "/ties.jsonl").readlines()[1])["iref"])
        wk = [r for r in rows if r["tie_a_iref"] == t2]; ot = [r for r in rows if r["tie_a_iref"] != t2]
        out["n2"] = (thr0, len(wk), sorted({r["resolving"] for r in wk}), sorted({r["nu_provisional"] for r in wk}), sum(r["resolving"] == "1" for r in ot),
                     wk[0]["dq_ppb"] if wk else None)
        assert 10.0 < thr0 <= 15.0 and wk and all(r["resolving"] == "0" and r["nu_provisional"] == "1" for r in wk) and out["n2"][4] > 0, out["n2"]
    return dict(a=a, b=b, c=c, d=dd, e=e, f=f, g=gg, h=h, i=i, j=j, j2=j2, k=k, l=l, n=n_, n2=n2), out


def selftest(mutants=True):
    # (m) segment selection (2026-11-11, MadHat): only a directory WITH meta.json is a segment; an empty newer one is skipped,
    # and with none at all the answer is None (wait), never a crash.  FIRES on the pre-fix newest_segment (mtime only).
    import tempfile as _tf
    with _tf.TemporaryDirectory() as _b:
        _good = os.path.join(_b, "Host-X-ch33-20261110T040452Z"); os.makedirs(_good); open(os.path.join(_good, "meta.json"), "w").write("{}")
        _empty = os.path.join(_b, "Host-X-ch33-20261111T040000Z"); os.makedirs(_empty)
        os.utime(_good, (1e9, 1e9)); os.utime(_empty, (2e9, 2e9))
        assert newest_segment(_b, "Host") == _good, newest_segment(_b, "Host")
        os.remove(os.path.join(_good, "meta.json")); assert newest_segment(_b, "Host") is None
    print("  (m) segment selection: an empty newer directory is skipped; no segment -> None (wait)   PASS", flush=True)
    import tempfile, shutil
    old_ref = tc.T_REF; tc.T_REF = 1794200000.0
    g = globals()
    try:
        base = tempfile.mkdtemp(); C, out = _cases(base)
        for k in ("a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "j2", "k", "l", "n", "n2"): C[k]()
        print(f"  (a) truth: {out['a'][0]} rows, max abs z err {out['a'][1]:.3f} ns (dongle wanders mid-stretch: pilot carry)   PASS")
        print(f"  (b) unreported 32-sample (1-cell) loss after a tie: {out['b'][0]} cell_jump row(s); other rows max err {out['b'][1]:.3f} ns   PASS")
        print(f"  (c) reported 3-cell drop: blocks {out['c'][0]}, max err {out['c'][1]:.3f} ns   PASS")
        print(f"  (d) bounded-slice pilot_phase vs full file: max {out['d']:.2e} rad   PASS")
        print(f"  (e) rise +6/-6 samples, host +7.0071 ms: max err {out['e6']:.3f} / {out['e-6']:.3f} ns   PASS")
        print("  (f) rise = -1 -> anchor none, no cell claim, never resolving; f_sb states   PASS")
        print(f"  (g) unvalidated rise 0.4 s off: reported only -- {out['g'][0]} rows in {out['g'][1]} block, no cell claim, z kept   PASS")
        print(f"  (h) +60 ppb PHC step at a tie, LOCKED: windows {out['h'][0]}, max err {out['h'][1]:.3f} ns; HOLDOVER log -> wide   PASS")
        print(f"  (i) 3-cell loss before tie 3, reported 62 s after the stretch: blocks {out['i'][0]}, max err {out['i'][1]:.3f} ns   PASS")
        print(f"  (j) 2 % second path at +1.031 us: dropped {out['j'][1]*100:.2f} %, max err {out['j'][0]:.3f} ns [{out['j'][2]}]   PASS")
        print(f"  (j2) no separation + 200 ns echo wander: {out['j2'][1]} fields dropped, wander kept in z, max err {out['j2'][0]:.3f} ns   PASS")
        print(f"  (k) commanded slew mid-pair: {out['k'][0]} split rows ({out['k'][1]}, {out['k'][3]} fields), chained T after the slew within {out['k'][2]:.3f} ns of truth   PASS")
        print(f"  (k2) split pair's z against truth, per field: {out['k2'][0]} fields before the move max abs err {out['k2'][2]:.3f} ns, {out['k2'][1]} after {out['k2'][3]:.3f} ns, {out['k2'][4]} reported inside it   PASS")
        print(f"  (l) unexplained +30 ppb mid-pair: {out['l'][0]} rows, {out['l'][1]} from that pair   PASS")
        print("  (n) unexplained-change threshold from the host's own scatter: " + ", ".join(f"{k_} {v_:.1f}" for k_, v_ in out["n"].items()) + " ppb; older-schema output refused   PASS")
        print(f"  (k3) split rows' sigma carries the prior term: {out['k3'][1]:.1f}-{out['k3'][2]:.1f} ns against {out['k3'][0]:.2f} ns for plain rows   PASS")
        print(f"  (n2) +10 ppb mid-pair under a {out['n2'][0]:.1f} ppb threshold: {out['n2'][1]} rows kept (dq {out['n2'][5]} ppb), provisional, none resolving; {out['n2'][4]} other rows resolve   PASS")
        if mutants:
            # each rule removed in turn: its case must now FAIL
            M = {}
            def run_mut(name, case, patch, undo):
                patch()
                try: C2, _ = _cases(tempfile.mkdtemp()); C2[case](); M[name] = "DID NOT FIRE"
                except AssertionError: M[name] = "fired"
                finally: undo()
            sv_ps = g["pilot_slice"]; sv_jump = g["JUMP"]; sv_ev = Reducer._events; sv_anch = list(ANCHORS)
            def ps_zero(d, rows, chunk):
                gi, ph = sv_ps(d, rows, chunk); return gi, ph * 0.0
            def ps_norebase(d, rows, chunk):
                gi, ph = sv_ps(d, rows, chunk); return gi - (rows[0]["n0"] // chunk) * chunk, ph
            def ev_nodrop(self, ev): sv_ev(self, [x for x in ev if x.get("ev") != "drop"])
            run_mut("(a) no pilot carry", "a", lambda: g.__setitem__("pilot_slice", ps_zero), lambda: g.__setitem__("pilot_slice", sv_ps))
            run_mut("(b) no anchor cell-jump check", "b", lambda: g.__setitem__("JUMP", np.inf), lambda: g.__setitem__("JUMP", sv_jump))
            # (c) is layered: with drop reports ignored the anchor's cell-jump check must still catch it (so that mutant must NOT
            # fire); with BOTH removed it must fire.
            run_mut("(c) drop reports ignored, anchor kept [expect caught]", "c", lambda: setattr(Reducer, "_events", ev_nodrop), lambda: setattr(Reducer, "_events", sv_ev))
            def both():
                Reducer._events = ev_nodrop; g["JUMP"] = np.inf
            def unboth():
                Reducer._events = sv_ev; g["JUMP"] = sv_jump
            run_mut("(c) drop reports AND anchor check removed", "c", both, unboth)
            run_mut("(d) slice not rebased to global", "d", lambda: g.__setitem__("pilot_slice", ps_norebase), lambda: g.__setitem__("pilot_slice", sv_ps))
            run_mut("(e) no SDP0 anchor (tt6 host-time)", "e", lambda: ANCHORS.clear(), lambda: ANCHORS.extend(sv_anch))
            def nu_narrow():
                g["NU_DEPART"] = np.inf; ModeSource.at = lambda self, t: "LOCKED"
            sv_dep = g["NU_DEPART"]; sv_at = ModeSource.at
            def un_nu():
                g["NU_DEPART"] = sv_dep; ModeSource.at = sv_at
            run_mut("(h) nu never widens (always narrow, history kept)", "h", nu_narrow, un_nu)
            run_mut("(i) drop rule only up to the stretch start", "i", lambda: g.__setitem__("DROP_FWD", False), lambda: g.__setitem__("DROP_FWD", True))
            sv_sep = dict(HOP_SEP)
            def un_sep():
                HOP_SEP.clear(); HOP_SEP.update(sv_sep)
            run_mut("(j) no separation configured (gate off)", "j", lambda: HOP_SEP.__setitem__(("SynthHat", "ch33"), (None, "mutant")), un_sep)
            run_mut("(j2) a separation assumed where none is measured", "j2", lambda: HOP_SEP.__setitem__(("SynthNoSep", "ch33"), (300e-9, "mutant")), un_sep)
            sv_cmd = ModeSource.command
            run_mut("(k) commanded move ignored (treated as unexplained)", "k", lambda: setattr(ModeSource, "command", lambda self, a, b: None), lambda: setattr(ModeSource, "command", sv_cmd))
            run_mut("(l) mid-pair check off (b-end prior used)", "l", lambda: g.__setitem__("NU_DEPART", np.inf), lambda: g.__setitem__("NU_DEPART", sv_dep))
            run_mut("(k2) split closure spread linearly along the pair", "k", lambda: g.__setitem__("SPLIT_CLOSURE_STEP", False), lambda: g.__setitem__("SPLIT_CLOSURE_STEP", True))
            sv_val = g["DEP_VALID"]
            run_mut("(n2) no validated-range limit (an 8-15 ppb pair may resolve)", "n2", lambda: g.__setitem__("DEP_VALID", np.inf), lambda: g.__setitem__("DEP_VALID", sv_val))
            sv_max = g["DEP_MAX"]; sv_k = g["DEP_K"]
            run_mut("(n) threshold cap removed (a wild host admits a 30 ppb change)", "n", lambda: g.__setitem__("DEP_MAX", np.inf), lambda: g.__setitem__("DEP_MAX", sv_max))
            run_mut("(n) threshold not scaled (fixed floor on a noisy host)", "n", lambda: g.__setitem__("DEP_K", 0.0), lambda: g.__setitem__("DEP_K", sv_k))
            for k, v in M.items(): print(f"  mutant {k}: {v}")
            exp = {k: ("DID NOT FIRE" if "[expect caught]" in k else "fired") for k in M}
            assert M == exp, (M, exp)
        shutil.rmtree(base, ignore_errors=True)
    finally:
        tc.T_REF = old_ref
    print("selftest OK")
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
