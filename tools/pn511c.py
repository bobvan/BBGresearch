#!/usr/bin/env python3
"""pn511c -- continuous-arm STEP 1 reducer (docs/design/continuous-arm.md; Bob's go 2026-11-08; the lead writes, Survey reviews).

CAUSAL, PER HOST, FILE-ONLY.  Tails the newest contobs standing segment (~/contobs/standing/<Host>-<serial>-ch<N>-*), and each
time a NEW tie row lands in its ties.jsonl, maps the UHF stretch between the previous tie and this one with tt6's arithmetic
(tools/contobs_reduce/ttcore.py: pilot carry, the counted 2-sample retune, tt6's field gate and tie gate, the wrapped closure
spread between the ties) and appends one row per 30 s interval to a CSV.  Reads contobs's files only: touches no radio, pin or
bbgld state.  Bounded: it never loads a whole-day file -- chunks/fields are read from byte offsets, pilot500.c64 by slice.

WHAT IS NOT tt6 (each flagged in the output):
  * nu (PHC-minus-carrier rate) is CAUSAL: tt6's median-|closure| grid over the closures seen so far, searched only within
    +-NU_WIN of the prior median(eps_pilot - eps_tie) (tt6 CHECK 2: that difference is -nu to ~3 ppb), so a few closures
    cannot alias; `nu_provisional` until NU_MIN closures.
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

  pn511c.py --host MadHat [--base ~/contobs/standing] [--out /var/lib/bbgld/pn511c-obs.csv] [--state ...] [--once]
  pn511c.py --selftest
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
INTERVAL_S = 30.0; NU_WIN = 10e-9; NU_MIN = 6; MARGIN_S = 3.9e-6; JUMP = P / 4
COLS = ["t_mid_unix", "host", "station", "z_ns", "sigma_ns", "n_fields", "n_hop_segment", "tie_a_iref", "tie_b_iref", "chain_block", "nu_ppb",
        "nu_provisional", "closure_ns", "anchor_src", "cell_claim", "cell_resid_ns", "cell_jump", "cell_margin_low", "resolving",
        "eps_tie_ppm", "fsb_pred_hz", "fsb_state", "segment"]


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
    def __init__(self, host, seg_dir, out, state=None):
        self.host = host; self.d = seg_dir.rstrip("/") + "/"; self.out = out; self.state_path = state
        self.m = json.load(open(self.d + "meta.json")); self.FS = self.m["FS"]; self.CH = self.m["CHUNK"]
        self.station = f"ch{self.m.get('chan', '?')}"
        self.off = {"chunks": 0, "fields": 0, "events": 0, "ties": 0}
        self.C = []; self.F = []; self.trans_hi = []; self.drops = set(); self.ties = []
        self.closures = []; self.T = {}; self.block = 0; self.ref = {}; self.zlast = {}; self.prev_tie = None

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
            if self.prev_tie is not None: n += self.process(self.prev_tie, tie)
            self.prev_tie = tie
            self._trim(tie["n0"])
        return n

    def _trim(self, n_keep):
        self.C = [r for r in self.C if r["n0"] >= n_keep - self.CH]
        self.F = [r for r in self.F if r["g"] >= n_keep - self.CH]
        self.ties = self.ties[-4:]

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

    def nu_now(self, prior):
        """Causal nu: tt6's median-|closure| grid over the closures so far, within +-NU_WIN of the prior."""
        D = np.array([c[0] for c in self.closures]); L = np.array([c[1] for c in self.closures])
        grid = np.arange(prior - NU_WIN, prior + NU_WIN, 0.002e-9)
        cost = np.array([np.median(np.abs(tc.wrap(D - v * L))) for v in grid])
        return float(grid[np.argmin(cost)]), len(D) < NU_MIN

    def process(self, ta, tb):
        """Map the UHF stretch between ties ta and tb, chain, anchor, write rows."""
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
        # NOT tt6 (flagged): a drop REPORTED between tie a's iref and this stretch's start breaks the sample count under tie a's
        # y, and a whole-cell loss there passes the wrapped closure.  tt6's drop_after rule only looks AFTER a segment.
        if any(ta["iref"] <= dn <= rec["lo"] for dn in self.drops):
            print(f"   {self.host}: drop reported between tie {ta['iref']} and the stretch at {rec['lo']:.0f} -- chain broken", flush=True)
            self.T.pop(tb["iref"], None); self.T.pop(ta["iref"], None); return 0
        # prior: the PILOT slope fitted at each end (tt6's fa, fb) minus that end's tie eps -- tie-local, so dongle wander
        # inside the stretch cannot bias it (tt6 CHECK 2: eps_tie - eps_pilot = -nu to ~3 ppb sd)
        pa, pb = rec["eps_pilot_ends"]; prior = 0.5 * ((pa - rec["a"]["eps_tie"]) + (pb - rec["b"]["eps_tie"]))
        self.closures.append((rec["b"]["tau"] - rec["a"]["tau"] - (rec["b"]["y"] - rec["a"]["y"]), rec["b"]["s"] - rec["a"]["s"]))
        nu, prov = self.nu_now(prior)
        A = {k: anchor_of(t, ctx) for k, t in (("a", ta), ("b", tb))}
        # ONLY A VALIDATED ANCHOR ACTS (places a new block's cell, breaks the chain on a jump).  An unvalidated one (today's
        # sdp0_rise_sample) is REPORTED only: the 11-08 replay put it at the epoch start (retune transient), +-0.5 s off.
        V = {k: (A[k] is not None and bool(A[k][3])) for k in A}
        anc = (lambda a_: a_["tau"] + P * np.round((A["a"][0] - a_["tau"]) / P)) if V["a"] else None
        st, Ta, w, nb = tc.chain_step(self.T, rec, nu, self.host, anchor=anc)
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
        t_f = tc.field_times(rec, Ta, w, nu)
        zf = (t_f + float(Fraction(int(tc.T_REF)) % TF_EXACT)) % TF   # PHC time of the field folded on TF (T_REF exact)
        z0 = self.zlast.get(self.block)
        zf = np.unwrap(zf * 2 * np.pi / TF) * TF / (2 * np.pi)
        if z0 is not None: zf += TF * np.round((z0 - zf[0]) / TF)
        self.zlast[self.block] = float(zf[-1])
        th = rec["th"]
        # PATH-HOP gate, tt6's (post-hoc 10-16) ported to ONE site: drop a field more than 500 ns from the 61-s running median
        # of 1-s medians (FoB1's second path sits at +1.03 us; tt6 applies this to the paired two-site D, which pn511c never forms)
        sec = np.floor(th - th[0]).astype(int); ns_ = sec.max() + 1; m1 = np.full(ns_, np.nan)
        o = np.argsort(sec, kind="stable"); su = np.unique(sec)
        for k_, v_ in zip(su, np.split(zf[o], np.where(np.diff(sec[o]))[0] + 1)): m1[k_] = np.median(v_)
        base_ = np.array([np.nanmedian(m1[max(0, i - 30):i + 31]) for i in range(ns_)])
        keepf = np.abs(zf - base_[sec]) < 500e-9; nhop = int((~keepf).sum())
        zf = zf[keepf]; th = th[keepf]
        bins = np.floor((th + tc.T_REF) / INTERVAL_S).astype(np.int64)
        src = A["b"][2] if A["b"] is not None else "none"; validated = V["a"] and V["b"]
        claim = validated and self.block in self.ref and not jump
        eps = tb["eps_tie_ppm"]; fs_state = fsb_state(min(abs(ta["eps_tie_ppm"]), abs(eps)))
        resid = res.get("b"); margin_low = validated and resid is not None and self.block in self.ref and abs(resid - self.ref[self.block]) > MARGIN_S
        rows = []
        for bn in np.unique(bins):
            q = bins == bn; nq = int(q.sum())
            if nq < 20: continue
            rows.append({"t_mid_unix": f"{(bn + 0.5) * INTERVAL_S:.1f}", "host": self.host, "station": self.station,
                         # a cell_jump segment keeps its row (the record) but NOT its z: that z is wrong by whole cells
                         "z_ns": "" if jump else f"{np.mean(zf[q]) * 1e9:.3f}", "sigma_ns": "" if jump else f"{np.std(zf[q]) / np.sqrt(nq) * 1e9:.3f}", "n_fields": nq, "n_hop_segment": nhop,
                         "tie_a_iref": ta["iref"], "tie_b_iref": tb["iref"], "chain_block": self.block, "nu_ppb": f"{nu * 1e9:.3f}",
                         "nu_provisional": int(prov), "closure_ns": f"{w * 1e9:.3f}", "anchor_src": src, "cell_claim": int(claim),
                         "cell_resid_ns": "" if resid is None else f"{resid * 1e9:.1f}", "cell_jump": int(jump),
                         "cell_margin_low": int(margin_low),
                         "resolving": int(claim and validated and not margin_low and fs_state != "slowbeat"),
                         "eps_tie_ppm": f"{eps:.4f}", "fsb_pred_hz": f"{28.8e6 * abs(eps) * 1e-6:.3f}", "fsb_state": fs_state,
                         "segment": os.path.basename(self.d.rstrip("/"))})
        new = not os.path.exists(self.out)
        with open(self.out, "a", newline="") as fh:
            wcsv = csv.DictWriter(fh, COLS)
            if new: wcsv.writeheader()
            wcsv.writerows(rows)
        return len(rows)


def newest_segment(base, host):
    c = sorted(glob.glob(os.path.join(os.path.expanduser(base), f"{host}-*-ch*-*")), key=os.path.getmtime)
    return c[-1] if c else None


def main():
    ap = argparse.ArgumentParser(description="continuous-arm step 1 reducer (file-only, read-only on hardware)")
    ap.add_argument("--host"); ap.add_argument("--base", default="~/contobs/standing")
    ap.add_argument("--out", default="/var/lib/bbgld/pn511c-obs.csv"); ap.add_argument("--seg")
    ap.add_argument("--from-start", action="store_true", help="replay a whole segment (offline), not from its newest tie")
    ap.add_argument("--once", action="store_true"); ap.add_argument("--poll-s", type=float, default=10.0)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    seg = a.seg or newest_segment(a.base, a.host); r = None; cur = None
    while True:
        seg = a.seg or newest_segment(a.base, a.host)
        if seg and seg != cur:                                    # a rollover: new segment, new chain
            r = Reducer(a.host, seg, a.out)
            if not a.from_start: r.start_at_latest_tie()
            else: r._events([])
            cur = seg; print(f"pn511c: following {os.path.basename(seg)}", flush=True)
        n = r.poll() if r else 0
        if n: print(f"pn511c: {n} rows", flush=True)
        if a.once: return
        time.sleep(a.poll_s)


# ---------------------------------------------------------------- selftest: a synthetic contobs segment with known truth
def _synth(d, ed0=0.10e-6, ed1=0.15e-6, nu=48.8e-9, p0=0.123456e-3, nuhf=4, nepochs=4, uhf_s=60.0, drop=None, slip32=None,
           rise_off_samp=0, host_off=0.0, edge=True):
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
    phc = lambda n: cfun(sp(n)) * (1 + nu) + p0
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
        if drop and drop[2]: f.write(json.dumps({"ev": "drop", "n0": int(drop[0] // CH * CH)}) + "\n")
    # fields: carrier times k*TF + phi0 -> recorded index by inverting sp(c^-1); UHF only
    rng = np.random.default_rng(1); F = []
    n_ = 0
    for kind, n in plan:
        if kind == "uhf":
            lo, hi = n_, n_ + n * CH
            nn = np.arange(lo, hi, 64.0); cc = phc(nn)                    # fields at fixed PHC phase: truth constant per interval
            ks = np.arange(np.ceil(cc[0] / TF), np.floor(cc[-1] / TF)); g = np.interp(ks * TF + 0.37e-3, cc, nn)
            g = g + rng.normal(0, 0.001, g.size)                   # 0.5 ns per field: keeps the gate MAD > 0, far under 1 ns
            for x in g: F.append({"g": float(x), "s": 20.0, "j0": int(x)})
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
                      "eps_tie_ppm": float((1.0 / (FS * (cfun(s_ + 1e4) - cfun(s_ - 1e4)) / 2e4 * (1 + nu)) - 1) * 1e6), "snr_med_db": 50.0,
                      "sdp0_rise_sample": int(round(n_r)) + rise_off_samp,
                      **({"sdp0_edge": {"sample": int(round(n_r)) + rise_off_samp, "sigma_s": 0.5 / FS, "validated": True}} if edge else {})})
        n_ += n * CH
    with open(d + "/ties.jsonl", "w") as f:
        for r in T: f.write(json.dumps(r) + "\n")
    meta = {"FS": FS, "CHUNK": CH, "DEC": CO.DEC, "chan": 33, "pilot_nominal_hz": nom, "pilot_mix_hz": 0.0, "pilot_mix_nominal_hz": 0.0}
    json.dump(meta, open(d + "/meta.json", "w"))
    return phc, T0


def _run(d, out):
    r = Reducer("SynthHat", d, out); r._events([]); r.poll()
    if not os.path.exists(out): return []
    return list(csv.DictReader(open(out)))


def _truth_rows(d, phc, T0):
    """Truth per 30 s interval, same binning: mean of (PHC time of each kept-UHF field) folded like the reducer."""
    F = [json.loads(l) for l in open(d + "/fields.jsonl")]; C = [json.loads(l) for l in open(d + "/chunks.jsonl")]
    g = np.array([f["g"] for f in F]); n0 = np.array([c["n0"] for c in C]); th = np.array([c["t"] for c in C])
    tp = phc(g) + (T0 - tc.T_REF)                                   # PHC time relative to T_REF
    return g, tp, np.interp(g, n0, th)


def _cases(base):
    """Each selftest case as a function that ASSERTS; the mutant runner re-runs one with its rule removed and expects a failure."""
    CH = 1048576
    def case(name, **kw):
        d = os.path.join(base, name); phc, T0 = _synth(d, **kw); out = os.path.join(base, name + ".csv")
        if os.path.exists(out): os.remove(out)
        return d, phc, T0, _run(d, out)
    def zerr(d, phc, T0, rows):
        g, tp, th = _truth_rows(d, phc, T0)
        zt = (tp + float(Fraction(int(tc.T_REF)) % TF_EXACT)) % TF
        err = []
        for r in rows:
            if r["z_ns"] == "": continue
            q = np.floor(th / INTERVAL_S) == np.floor(float(r["t_mid_unix"]) / INTERVAL_S)
            if q.sum() < 20: continue
            e = float(r["z_ns"]) * 1e-9 - np.mean(zt[q]); err.append((e + TF / 2) % TF - TF / 2)
        return np.array(err) if err else np.array([np.inf])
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
    return dict(a=a, b=b, c=c, d=dd, e=e, f=f, g=gg), out


def selftest(mutants=True):
    import tempfile, shutil
    old_ref = tc.T_REF; tc.T_REF = 1794200000.0
    g = globals()
    try:
        base = tempfile.mkdtemp(); C, out = _cases(base)
        for k in "abcdefg": C[k]()
        print(f"  (a) truth: {out['a'][0]} rows, max abs z err {out['a'][1]:.3f} ns (dongle wanders mid-stretch: pilot carry)   PASS")
        print(f"  (b) unreported 32-sample (1-cell) loss after a tie: {out['b'][0]} cell_jump row(s); other rows max err {out['b'][1]:.3f} ns   PASS")
        print(f"  (c) reported 3-cell drop: blocks {out['c'][0]}, max err {out['c'][1]:.3f} ns   PASS")
        print(f"  (d) bounded-slice pilot_phase vs full file: max {out['d']:.2e} rad   PASS")
        print(f"  (e) rise +6/-6 samples, host +7.0071 ms: max err {out['e6']:.3f} / {out['e-6']:.3f} ns   PASS")
        print("  (f) rise = -1 -> anchor none, no cell claim, never resolving; f_sb states   PASS")
        print(f"  (g) unvalidated rise 0.4 s off: reported only -- {out['g'][0]} rows in {out['g'][1]} block, no cell claim, z kept   PASS")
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
