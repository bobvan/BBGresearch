#!/usr/bin/env python3
"""bbgnd_txfilter -- bbgnd's per-transmitter filter, OFFLINE PROTOTYPE (design: docs/design/bbgnd-transmitter-filter.md).

Input: each site's `bbgad@pn511` per-session log (pn511-obs*.csv).  For site s, transmitter (channel) j, slot k:

    y[s,j,k] = theta[j](t) + b[s,j] + c[s](t) + e[s,k] + n[s,j,k]     (mod H = 15,625 ns, y units)

  theta[j], omega[j]   transmitter field-clock phase (unwrapped, y units) and its rate (ns/s) -- STATES
  b[s,j]               constant path term for non-reference sites (geometry + delays + multipath) -- STATE; b[ref,j] = 0
  c[s]                 site clock against UTC via GPS: 0 +- sigma_c while the site has GNSS (both sites did, in shadow mode)
  e[s,k]               per-session term common to all channels at a site (MEASURED ~150 ns) -> correlated R, not a state
  n[s,j,k]             per-observation noise

VALIDATION (what decides whether this adds value): calibrate on a TRAINING span with every site updating; then WITHHOLD the
test site (treat it as in outage) and predict its clock c from its own y and the filter's theta, built from the other
sites alone.  Truth is 0 (it stayed GNSS-disciplined).  Report robust sd, 1-sigma COVERAGE (must be ~68 %), and a COAST
(also withhold the reference site's updates for N slots).  Noise parameters are fitted on TRAINING ONLY (maximum
likelihood); the test span never informs them.

    bbgnd_txfilter.py run --site FoB0=fob0.csv --site FoB1=fob1.csv --ref FoB1 --withhold FoB0 --train 50 --prep raw
    bbgnd_txfilter.py --selftest
"""
import argparse, csv, math, os, sys
import numpy as np

H = 15625.0                                   # ns, the comb's half-period cell
SLOT = 240.0                                  # s
# From this session start on, bbgad@pn511 places with its OWN causal smoothed eps (bbgad_pn511.smoothed_eps, 2026-10-11), so
# 'smooth' must not re-smooth: a median of already-smoothed values only adds its lag (~3.5 ppb, ~28 ns on ch33).
UPSTREAM_EPS_SMOOTH_T = 1791721440.0          # 2026-10-11 12:24:00Z (deploy/2026-10-11c)


def wrap(v):
    return (v + H / 2) % H - H / 2


FS = 2.048e6                                  # pn511 sample rate (both hosts), for a segment's time into its session


class Y(float):
    """An arrival y (ns, mod H) that also carries dt: its OBSERVATION time minus its slot start, seconds = (session start
    - slot*240) + sU/fs.  The filter's theta is the SigClock phase AT THE SLOT START, so the measurement model is
    y = theta + omega*dt + b (2026-10-11, Bob: 'fix the start-time handling').  Before, dt was taken as 0: MadHat's sessions
    start ~15 s late at :00/:20/:40, which put a 20-minute ~+110..170 ns sawtooth into the published phase, and the
    segment's own 3-8 s into the session left theta defined at an unstated, per-channel instant -- while bbgad_signet
    already evaluated it at the true observation time.  A plain float is dt = 0."""
    def __new__(cls, y, dt=0.0):
        o = float.__new__(cls, y); o.dt = float(dt); return o


def _dt(v):
    return getattr(v, "dt", 0.0)


# ------------------------------------------------------------------ input and the two preprocessing options
def load(path, prep="raw", train_slots=None):
    """{slot: {ch: y_ns}} for detected, epoch-consistent rows.  prep: 'raw' | 'smooth' (CAUSAL running median of the
    session eps over the previous 15 sessions replaces this session's own eps for segment placement) | 'closure' (subtract
    this segment's share of the session closure minus its TRAINING median).  Both measured to help in-sample (2026-10-06);
    Caleb's caution: closure interpolation is partly fitted to the residual it is judged on, so it is reported separately."""
    rows = [r for r in csv.DictReader(open(path)) if r.get("detected") == "1" and r.get("epoch_ok", "1") in ("1", "")]
    by = {}; t_of = {}
    for r in rows:
        # ONE session per slot, the EARLIEST (2026-10-11): pn511 may run several sessions per 240 s slot, and the earliest is
        # the grid-aligned one both sites capture together (bbgnd's OBS reader keeps the first per slot too)
        s, t = int(r["slot240"]), float(r["t_session_start"])
        if s in t_of and t > t_of[s] + 1.0: continue
        if s in t_of and t < t_of[s] - 1.0: by[s] = {}
        t_of[s] = min(t, t_of.get(s, t)); by.setdefault(s, {})[int(r["channel"])] = r
    slots = sorted(by)
    out = {}
    eps_hist = []
    t0 = slots[0] if slots else 0
    clos_train = [float(r["closure_ns"]) for s in slots if train_slots is None or s - t0 < train_slots
                  for r in by[s].values() if r.get("closure_ns")]
    cmed = float(np.median(clos_train)) if clos_train else 0.0
    for s in slots:
        R = by[s]; any_r = next(iter(R.values()))
        e_raw = float(any_r["eps_ppb"])
        e_sm = float(np.median(eps_hist[-15:])) if len(eps_hist) >= 5 else e_raw
        eps_hist.append(e_raw)
        chans = sorted(R)
        sB = None
        if len(chans) >= 2:                    # ep1 index: one segment stride after the last ATSC segment
            sl, sp = float(R[chans[-1]]["sU"]), float(R[chans[-2]]["sU"]); sB = sl + (sl - sp)
        out[s] = {}
        upstream = float(any_r["t_session_start"]) >= UPSTREAM_EPS_SMOOTH_T
        for ch, r in R.items():
            y = float(r["y_ns"]); sA = float(r["sA"]); sU = float(r["sU"]); dt = (sU - sA) / 2.048e6
            if prep == "smooth" and not upstream:
                y -= (e_raw - e_sm) * dt
            elif prep == "closure" and r.get("closure_ns") and sB:
                y -= (sU - sA) / (sB - sA) * (float(r["closure_ns"]) - cmed)
            out[s][ch] = Y(y, float(r["t_session_start"]) - s * SLOT + sU / FS)
    return out


# ------------------------------------------------------------------ the filter
class TxFilter:
    """State: per channel [theta, omega] then per non-reference site and channel b.  Plain numpy KF, one update per slot
    with a block R carrying the per-site shared term."""
    def __init__(self, chans, sites, ref, omega0=None, q_theta=1.0, q_omega=1e-6, q_b=1e-3, sd_n=None, sd_e=None, sd_c=10.0, b_init=None):
        self.chans, self.sites, self.ref = list(chans), list(sites), ref
        self.nb = [s for s in sites if s != ref]
        J = len(self.chans); self.n = 2 * J + J * len(self.nb)
        self.x = np.zeros(self.n); self.P = np.eye(self.n) * 1e12; self.init = False
        for j in range(J):
            self.P[2 * j + 1, 2 * j + 1] = 1e4 if omega0 is None else 25.0       # ns/s; a rate prior of 5 ppb when given
            if omega0 is not None: self.x[2 * j + 1] = omega0[self.chans[j]]
        self.q_theta, self.q_omega, self.q_b = q_theta, q_omega, q_b
        self.sd_n = sd_n or {s: 100.0 for s in sites}; self.sd_e = sd_e or {s: 100.0 for s in sites}; self.sd_c = sd_c
        self.t = None
        # b SEEDED FROM THE TRAINING MODE, not the first look (2026-10-06, measured): FoB0's ch24 arrival is bimodal and the
        # first slot happened to be the minority (echo) mode, so every majority observation then read as a -5.9 us outlier.
        for (site, ch), v in (b_init or {}).items():
            if site in self.nb and ch in self.chans:
                i = self.ib(site, self.chans.index(ch)); self.x[i] = v; self.P[i, i] = 250.0 ** 2

    def ib(self, site, j):
        return 2 * len(self.chans) + self.nb.index(site) * len(self.chans) + j

    def predict(self, t):
        if self.t is None: self.t = t; return
        dt = t - self.t; self.t = t
        if dt <= 0: return
        F = np.eye(self.n); Q = np.zeros((self.n, self.n))
        for j in range(len(self.chans)):
            F[2 * j, 2 * j + 1] = dt
            Q[2 * j, 2 * j] = self.q_theta * dt + self.q_omega * dt ** 3 / 3
            Q[2 * j, 2 * j + 1] = Q[2 * j + 1, 2 * j] = self.q_omega * dt ** 2 / 2
            Q[2 * j + 1, 2 * j + 1] = self.q_omega * dt
        for i in range(2 * len(self.chans), self.n): Q[i, i] = self.q_b * dt
        self.x = F @ self.x; self.P = F @ self.P @ F.T + Q

    def rows(self, site, chs, dts=None):
        Hm = np.zeros((len(chs), self.n))
        for r, ch in enumerate(chs):
            j = self.chans.index(ch); Hm[r, 2 * j] = 1.0
            Hm[r, 2 * j + 1] = 0.0 if dts is None else dts[r]          # theta at the slot start, observed dt later
            if site != self.ref: Hm[r, self.ib(site, j)] = 1.0
        Rm = np.eye(len(chs)) * self.sd_n[site] ** 2 + np.ones((len(chs), len(chs))) * (self.sd_e[site] ** 2 + self.sd_c ** 2)
        return Hm, Rm

    def unwrap(self, site, ch, y):
        Hm, _ = self.rows(site, [ch], [_dt(y)]); pred = float((Hm @ self.x)[0])
        return y + round((pred - y) / H) * H

    def update(self, site, obs, gate=5.0):
        """obs {ch: y}.  Returns (normalised innovation squared, n used, n gated)."""
        if not obs: return 0.0, 0, 0
        if not self.init:                      # first look: seed theta from the reference, b from the first other site
            for ch, y in obs.items():
                j = self.chans.index(ch)
                if site == self.ref: self.x[2 * j] = y - self.x[2 * j + 1] * _dt(y); self.P[2 * j, 2 * j] = 1e6
            if site == self.ref: self.init = True
            return 0.0, 0, 0
        chs = sorted(obs); z = np.array([self.unwrap(site, c, obs[c]) for c in chs])
        if site != self.ref:                   # an uninitialised b: seed it from this first look
            for c, zc in zip(chs, z):
                i = self.ib(site, self.chans.index(c))
                if self.P[i, i] > 1e11:
                    j = self.chans.index(c); self.x[i] = wrap(zc - self.x[2 * j] - self.x[2 * j + 1] * _dt(obs[c])); self.P[i, i] = 1e6
            z = np.array([self.unwrap(site, c, obs[c]) for c in chs])
        Hm, Rm = self.rows(site, chs, [_dt(obs[c]) for c in chs]); v = z - Hm @ self.x; S = Hm @ self.P @ Hm.T + Rm
        keep = np.abs(v) <= gate * np.sqrt(np.diag(S))
        ng = int((~keep).sum())
        if keep.sum() == 0: return 0.0, 0, ng
        Hm, Rm, v = Hm[keep], Rm[np.ix_(keep, keep)], v[keep]; S = Hm @ self.P @ Hm.T + Rm
        K = self.P @ Hm.T @ np.linalg.inv(S); self.x = self.x + K @ v; self.P = (np.eye(self.n) - K @ Hm) @ self.P
        return float(v @ np.linalg.solve(S, v)), int(keep.sum()), ng

    def clock_estimate(self, site, obs):
        """A WITHHELD site's clock from its own obs and the predicted theta/b: GLS over channels.  Returns (c_hat, sigma)."""
        chs = sorted(obs)
        if not chs: return None, None
        z = np.array([self.unwrap(site, c, obs[c]) for c in chs])
        Hm, Rm = self.rows(site, chs, [_dt(obs[c]) for c in chs]); r = z - Hm @ self.x
        Rm = Rm - np.ones_like(Rm) * self.sd_c ** 2            # c is what we estimate, not noise
        S = Hm @ self.P @ Hm.T + Rm
        keep = np.ones(len(chs), bool)
        sd = np.sqrt(np.diag(S))
        # ROBUST (2026-10-06, measured): FoB0's ch24 arrival is BIMODAL -- ~1/3 of slots land ~5.9 us early (a strong
        # reflection winning the fold on the indoor feed), and ch19 sometimes +1.3 us.  Unchecked, GLS averaged them in and
        # biased the withheld clock by ~-1.9 us.  Start from the MEDIAN channel (a GLS start sits between the modes and flags
        # every channel), drop the single worst channel while it is > 4 sigma from the median of the rest, then GLS.
        while keep.sum() > 1:
            idx = np.where(keep)[0]; m = float(np.median(r[idx]))
            dev = np.abs(r - m) / sd; dev[~keep] = -1; w = int(np.argmax(dev))
            if dev[w] <= 4.0: break
            if keep.sum() == 2:                 # two left that disagree: keep the one nearer its own prediction (smaller |r|)
                a, b2 = idx; keep[a if abs(r[a]) > abs(r[b2]) else b2] = False; break
            keep[w] = False
        idx = np.where(keep)[0]; Sk = S[np.ix_(idx, idx)]; one = np.ones(len(idx)); Si = np.linalg.inv(Sk)
        var = 1.0 / float(one @ Si @ one); c = float(var * (one @ Si @ r[idx]))
        self.dropped = int((~keep).sum())
        return c, math.sqrt(var)


# ------------------------------------------------------------------ the experiment
def b_modes(data, ref, train, omega0=None):
    """Per non-reference site and channel: the MODE of wrap(y_site - y_ref) over the training span (250 ns bins, refined by the
    median of the modal cluster).  Same-slot differences cancel the transmitter, so no model is needed for this."""
    out = {}
    t0 = min(min(d) for d in data.values() if d)
    for site, d in data.items():
        if site == ref: continue
        chans = {c for s in d for c in d[s]}
        for ch in chans:
            om = (omega0 or {}).get(ch, 0.0)            # each arrival moved to its slot start (dt differs between sites)
            v = np.array([wrap((d[s][ch] - om * _dt(d[s][ch])) - (data[ref][s][ch] - om * _dt(data[ref][s][ch])))
                          for s in d if s - t0 < train and s in data[ref] and ch in d[s] and ch in data[ref][s]])
            if v.size < 5: continue
            h = np.round(v / 250.0); vals, cnt = np.unique(h, return_counts=True); m = vals[np.argmax(cnt)] * 250.0
            near = v[np.abs(wrap(v - m)) < 750.0]; out[(site, ch)] = float(np.median(near)) if near.size else m
    return out


def run(data, ref, held, train, prep_label="", params=None, coast=0, quiet=False, omega0=None):
    slots = sorted(set().union(*[set(d) for d in data.values()]))
    chans = sorted({c for d in data.values() for s in d for c in d[s]})
    t0 = slots[0]
    p = params or {}
    f = TxFilter(chans, list(data), ref, omega0=omega0, b_init=b_modes(data, ref, train, omega0), **p)
    ll = 0.0; nll = 0; res = []; gated = 0
    coast_left = 0
    for s in slots:
        f.predict((s - t0) * SLOT)
        k = s - t0
        if k >= train and held in data and s in data[held]:       # TEST: estimate the withheld site BEFORE any update
            c, sig = f.clock_estimate(held, data[held][s])
            if c is not None: res.append((k, c, sig))
        if ref in data and s in data[ref]:
            if coast and k >= train:
                if coast_left == 0 and (k - train) % (coast * 2) == 0: coast_left = coast
                if coast_left > 0: coast_left -= 1
                else:
                    q, nused, ng = f.update(ref, data[ref][s]); gated += ng
            else:
                q, nused, ng = f.update(ref, data[ref][s]); gated += ng
                if k < train: ll += q; nll += nused
        for site in data:
            if site == ref: continue
            if site == held and k >= train: continue                  # withheld in the test span
            if s in data[site]:
                q, nused, ng = f.update(site, data[site][s]); gated += ng
                if k < train: ll += q; nll += nused
    return f, res, (ll / max(nll, 1)), gated


def summarise(res, label):
    if not res: return f"{label}: no test points"
    c = np.array([r[1] for r in res]); s = np.array([r[2] for r in res])
    med = float(np.median(c)); rsd = float(np.median(np.abs(c - med)) * 1.4826)
    cov = float(np.mean(np.abs(c) <= s)); n = len(c)
    hr = n // 15; hav = c[:hr * 15].reshape(hr, 15).mean(1) if hr else np.array([np.nan])
    return (f"{label}: n={n}  bias {med:+.0f} ns  robust sd {rsd:.0f} ns  hourly sd {np.std(hav):.0f} ns  "
            f"median claimed sigma {np.median(s):.0f} ns  1-sigma coverage {cov * 100:.0f} %")


def fit_params(data, ref, held, train, omega0):
    """Maximum likelihood on the TRAINING span only: pick the noise set whose training NIS per observation is nearest 1
    and whose summed log-likelihood is best.  A coarse grid on purpose -- this is a prototype."""
    best = None
    for sn in (30.0, 80.0, 150.0):
        for se in (50.0, 100.0, 150.0, 250.0):
            for qw in (1e-7, 1e-6, 1e-5):
                p = {"sd_n": {s: sn for s in data}, "sd_e": {s: se for s in data}, "q_omega": qw, "q_theta": 1.0}
                f, _, nis, _ = run(data, ref, held, train, params=p, omega0=omega0)
                score = abs(math.log(max(nis, 1e-9)))
                if best is None or score < best[0]: best = (score, p, nis)
    return best[1], best[2]


def _selftest_one_session_per_slot():
    """Two sessions in one 240 s slot (pn511 at a 30 s cadence, 2026-10-11): load keeps the EARLIEST whole session, in either
    file order -- the grid-aligned one both sites capture together."""
    import tempfile
    cols = ["t_session_start", "slot240", "channel", "detected", "epoch_ok", "y_ns", "sA", "sU", "eps_ppb", "closure_ns"]
    s = 7464000; base = s * 240
    def row(t, ch, y): return {"t_session_start": t, "slot240": s, "channel": ch, "detected": 1, "epoch_ok": 1, "y_ns": y,
                               "sA": 0, "sU": 1000, "eps_ppb": 0, "closure_ns": ""}
    early, late = [row(base + 3, 19, 111), row(base + 3, 24, 222)], [row(base + 33, 19, 999), row(base + 33, 24, 888)]
    for order in (early + late, late + early):
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".csv", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(order)
        out = load(f.name); os.unlink(f.name)
        assert out[s][19] == 111 and out[s][24] == 222, out


def _selftest_empty_clock():
    """A clock whose observations were ALL dropped (MadHat in HOLDOVER, 2026-12-23: its GNSS-good observations aged out of the
    window and every PN511 solve died in b_modes with min() of an empty set, 2026-12-24 04:56Z to 12-29).  b_modes must skip it:
    the reference alone gives no biases; with a third clock present, that clock's bias is still found."""
    s0 = 7464000
    ref = {s0 + k: {19: 1000.0 + 3 * k} for k in range(20)}
    other = {s0 + k: {19: 1000.0 + 3 * k + 2500.0} for k in range(20)}
    assert b_modes({"NewHat": ref, "MadHat": {}}, "NewHat", 40) == {}
    out = b_modes({"NewHat": ref, "MadHat": {}, "Third": other}, "NewHat", 40)
    assert list(out) == [("Third", 19)] and abs(out[("Third", 19)] - 2500.0) < 130, out


def _selftest():
    _selftest_one_session_per_slot()
    _selftest_empty_clock()
    rng = np.random.default_rng(11)
    om = {19: 92.46, 24: 78.93, 33: 22.85}; b0 = {19: 5929.0, 24: 7485.0, 33: 5641.0}
    N = 140; th = {c: rng.uniform(0, H) for c in om}; data = {"FoB0": {}, "FoB1": {}}
    for k in range(N):
        t = k * SLOT; e0, e1 = rng.normal(0, 120), rng.normal(0, 120)
        data["FoB0"][7463541 + k] = {c: (th[c] + om[c] * t + b0[c] + e0 + rng.normal(0, 60)) % H for c in om}
        data["FoB1"][7463541 + k] = {c: (th[c] + om[c] * t + e1 + rng.normal(0, 60)) % H for c in om}
    p = {"sd_n": {"FoB0": 60.0, "FoB1": 60.0}, "sd_e": {"FoB0": 120.0, "FoB1": 120.0}, "q_omega": 1e-7, "q_theta": 1.0}
    f, res, nis, _ = run(data, "FoB1", "FoB0", 40, params=p, omega0=om)
    c = np.array([r[1] for r in res]); s = np.array([r[2] for r in res])
    rsd = np.median(np.abs(c - np.median(c))) * 1.4826; cov = np.mean(np.abs(c) <= s)
    # theory per slot: e0 (120) + n0/sqrt(3) (35) + smoothed FoB1 terms (small): ~125-135 ns
    assert abs(np.median(c)) < 40 and 100 < rsd < 170 and 0.55 < cov < 0.82, (np.median(c), rsd, cov)
    # coasting 15 slots (1 h) on the rate alone must stay bounded with a known rate
    f2, res2, _, _ = run(data, "FoB1", "FoB0", 40, params=p, coast=15, omega0=om)
    c2 = np.array([r[1] for r in res2]); assert np.median(np.abs(c2)) < 300, np.median(np.abs(c2))
    # the COVERAGE check must be able to FAIL: a filter that ignores the shared per-session term claims too small a sigma
    pb = {**p, "sd_e": {"FoB0": 0.0, "FoB1": 0.0}}
    _, res3, _, _ = run(data, "FoB1", "FoB0", 40, params=pb, omega0=om)
    cov3 = np.mean(np.abs(np.array([r[1] for r in res3])) <= np.array([r[2] for r in res3]))
    assert cov3 < 0.45, f"coverage {cov3:.2f} with the shared term ignored -- the check cannot fire"
    # START-TIME HANDLING (2026-10-11): FoB0's sessions start 15 s late on every 5th slot and each channel's segment sits
    # 3-8 s into the session; theta at the SLOT START must not carry a 20-minute sawtooth.  Run it with the true dt and with
    # dt stripped (the old model) -- the stripped run must show the sawtooth, or the check cannot fire.
    sU = {19: 3.35, 24: 5.72, 33: 8.08}
    def late_data(strip):
        d = {"FoB0": {}, "FoB1": {}}; rg = np.random.default_rng(5)
        for k in range(N):
            for site, late, bb in (("FoB0", 15.0 if k % 5 == 0 else 0.4, b0), ("FoB1", 0.3, {c: 0.0 for c in om})):
                d[site][7463541 + k] = {}
                for c in om:
                    dt = late + sU[c]; y = (th[c] + om[c] * (k * SLOT + dt) + bb[c] + rg.normal(0, 30)) % H
                    d[site][7463541 + k][c] = float(y) if strip else Y(y, dt)
        return d
    saw = {}
    for strip in (False, True):
        dd = late_data(strip); f4 = TxFilter(sorted(om), ["FoB0", "FoB1"], "FoB1", omega0=om,
                                             b_init=b_modes(dd, "FoB1", 40, om), **{**p, "sd_e": {"FoB0": 1.0, "FoB1": 1.0}, "sd_n": {"FoB0": 30.0, "FoB1": 30.0}})
        err = {0: [], 1: []}
        for k in range(N):
            sl = 7463541 + k; f4.predict(k * SLOT)
            for site in ("FoB1", "FoB0"): f4.update(site, dd[site][sl])
            if k >= 40:
                e = wrap(f4.x[0] - th[19] - om[19] * k * SLOT)       # ch19 theta at the slot start vs truth
                err[int(k % 5 == 0)].append(e)
        saw[strip] = float(np.mean(err[1]) - np.mean(err[0]))
    assert abs(saw[False]) < 15 and abs(saw[True]) > 100, saw
    print(f"  start-time: late-slot minus on-time-slot theta error {saw[False]:+.0f} ns with dt in the model, {saw[True]:+.0f} ns "
          f"with it ignored (the 20-minute sawtooth)   PASS")
    print(f"selftest OK -- synthetic two sites: withheld clock bias {np.median(c):+.0f} ns, robust sd {rsd:.0f} ns (theory ~130), "
          f"coverage {cov * 100:.0f} % (drops to {cov3 * 100:.0f} % if the shared term is ignored); 1 h coasts bounded ({np.median(np.abs(c2)):.0f} ns median |err|)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="bbgnd per-transmitter filter, offline prototype")
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("run"); r.add_argument("--site", action="append", required=True, help="NAME=path.csv")
    r.add_argument("--ref", required=True); r.add_argument("--withhold", required=True); r.add_argument("--train", type=int, default=50)
    r.add_argument("--prep", default="raw", choices=("raw", "smooth", "closure")); r.add_argument("--coast", type=int, default=0)
    r.add_argument("--omega", default="19:92.46,24:78.93,33:22.85", help="per-channel rate prior, ns/s in y units ('' = none)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest or a.cmd is None:
        _selftest(); sys.exit(0)
    om = {int(k): float(v) for k, v in (x.split(":") for x in a.omega.split(","))} if a.omega else None
    data = {s.split("=")[0]: load(s.split("=")[1], a.prep, a.train) for s in a.site}
    p, nis = fit_params(data, a.ref, a.withhold, a.train, om)
    print(f"fitted on {a.train} training slots: sd_n {list(p['sd_n'].values())[0]:g}, sd_e {list(p['sd_e'].values())[0]:g}, "
          f"q_omega {p['q_omega']:g}  (training NIS/obs {nis:.2f})")
    _, res, _, g = run(data, a.ref, a.withhold, a.train, params=p, omega0=om, coast=a.coast)
    print(summarise(res, f"prep={a.prep} coast={a.coast}") + f"  gated {g}")
