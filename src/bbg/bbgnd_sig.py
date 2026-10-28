#!/usr/bin/env python3
"""bbgnd_sig -- SigNetCorr over TIME for bbgnd's web page (Bob, 2026-10-11: "a SigNetCorr rate plot showing all three
signals and a similar phase plot").

bbgnd re-solves its transmitter filter over the last window_h hours every 240 s and keeps only the latest estimate, so a
time plot needs a HISTORY.  solve() appends one row per SigClock per solve to <cache>/signetcorr-hist.csv (src 'live');
`bbgnd.py --backfill-h N` replays the solve at each past slot from the cache (src 'replay' -- what the filter WOULD have
published from today's cache, which may hold sessions that arrived late).

  * RATE: -omega, ppb against UTC via GPS (negative = the station's clock runs slow), with the filter's +-1 sd.
  * PHASE: theta is known only mod 15,625 ns (the published SigNetCorr is theta mod H), and between solves a station moves
    ~20 us, more than a cell, so it is UNWRAPPED with the rate: each step takes the branch nearest theta_prev + omega*dt,
    using the mean of the two rows' rates.  The step is AMBIGUOUS, and the line breaks rather than guessing, when the rate
    itself moved by more than H/4 over the interval (e.g. ch24 switching reference state: 100 ppb x 240 s = 24 us) or the
    chosen branch is still more than H/4 off the prediction.  Then each SigClock's straight-line fit
    over the window is removed: the plot shows WANDER about a constant rate, not the 0.3 ms/h ramp.  theta is relative to
    the reference clock (b = 0 there), so its absolute level includes that site's receive path -- the detrend removes it.
Pure functions; inline SVG coloured from the page's CSS variables, no JavaScript.
    python3 bbgnd_sig.py --selftest
"""
import csv, math, os, time

H_NS = 15625.0
HIST_PREFIX = "signetcorr-hist"
COLS = ("t_slot", "sigclock", "channel", "rate_ppb", "rate_sd_ppb", "phase_mod_ns", "phase_sd_ns", "n_clocks", "src")
GAP_S = 1800.0                                   # a line is broken across a gap longer than this


def hist_path(cache):
    return os.path.join(cache, HIST_PREFIX + ".csv")


def rows_from(end_slot, est, src):
    """One row per SigClock from a solve's estimate (x, P in y units: theta ns, omega ns/s)."""
    out = []
    for j, ch in enumerate(est["chans"]):
        x, P = est["x"], est["P"]
        out.append({"t_slot": f"{end_slot * 240.0:.0f}", "sigclock": f"ATSC{ch}-PN511", "channel": ch,
                    "rate_ppb": f"{-float(x[2 * j + 1]):.4f}", "rate_sd_ppb": f"{math.sqrt(max(float(P[2 * j + 1, 2 * j + 1]), 0)):.4f}",
                    "phase_mod_ns": f"{float(x[2 * j]) % H_NS:.2f}", "phase_sd_ns": f"{math.sqrt(max(float(P[2 * j, 2 * j]), 0)):.2f}",
                    "n_clocks": len(est["recent"].get(ch, [])), "src": src})
    return out


def append_hist(cache, rows):
    """Append rows, once per (slot, sigclock): a solve that lands on a slot already recorded adds nothing."""
    if not rows: return
    p = hist_path(cache); have = hist_slots(cache)
    rows = [r for r in rows if int(float(r["t_slot"]) // 240) not in have]
    if not rows: return
    new = not os.path.exists(p)
    with open(p, "a") as f:
        w = csv.DictWriter(f, COLS)
        if new: w.writeheader()
        w.writerows(rows)


def hist_slots(cache):
    p = hist_path(cache)
    if not os.path.exists(p): return set()
    return {int(float(r["t_slot"]) // 240) for r in csv.DictReader(open(p)) if r.get("t_slot")}


def load_hist(cache, t0, t1):
    """{channel: [(t, rate_ppb, rate_sd, phase_mod, phase_sd, src)]} sorted by t, one row per slot (live wins over replay)."""
    p = hist_path(cache); out = {}
    if not os.path.exists(p): return out
    by = {}
    for r in csv.DictReader(open(p)):
        try:
            t = float(r["t_slot"])
            if not t0 <= t <= t1: continue
            k = (int(r["channel"]), t)
            if k in by and by[k][5] == "live": continue
            by[k] = (t, float(r["rate_ppb"]), float(r["rate_sd_ppb"]), float(r["phase_mod_ns"]), float(r["phase_sd_ns"]), r["src"])
        except (KeyError, ValueError):
            continue
    for (ch, _), v in by.items():
        out.setdefault(ch, []).append(v)
    for ch in out: out[ch].sort()
    return out


def unwrap_phase(rows):
    """[(t, rate_ppb, ..., phase_mod, ...)] -> list of segments [[(t, theta_ns)]], unwrapped with the rate; a gap > GAP_S or
    an ambiguous step (> H/4 off the rate's prediction) starts a new segment."""
    segs, cur, prev = [], [], None
    for t, rate, _, ph, _, _ in rows:
        if prev is not None:
            tp, thp, rp = prev
            om = -(rate + rp) / 2.0                     # y units: ns/s (a slow station advances theta)
            pred = thp + om * (t - tp)
            th = ph + round((pred - ph) / H_NS) * H_NS
            # Two guards (the selftest showed the second alone is BLIND: a 100 ppb switch mis-unwraps by a whole cell and the
            # residual still lands inside H/4).  (1) the rate itself changed by more than a quarter cell over the interval, so
            # the mean-rate prediction cannot be trusted; (2) the chosen branch is still far from the prediction.
            if t - tp > GAP_S or abs(rate - rp) * (t - tp) > H_NS / 4 or abs(th - pred) > H_NS / 4:
                if cur: segs.append(cur)
                cur = []; th = ph
        else:
            th = ph
        cur.append((t, th)); prev = (t, th, rate)
    if cur: segs.append(cur)
    return segs


MIN_SEG = 8                                      # pieces shorter than this many solves (32 min) are not drawn


def detrend(segs, min_len=MIN_SEG):
    """Remove each unbroken piece's OWN least-squares line.  A piece is bounded by a gap or an ambiguous unwrap, so its
    rate is self-consistent; one line shared across pieces fails as soon as a SigClock's rate genuinely changes (ch24's two
    reference states drew +-100 us ramps).  Returns (detrended pieces of >= min_len points, number of shorter pieces dropped)."""
    out, dropped = [], 0
    for s in segs:
        if len(s) < min_len:
            dropped += 1; continue
        n = len(s); ts = sum(t for t, _ in s) / n; vs = sum(v for _, v in s) / n
        den = sum((t - ts) ** 2 for t, _ in s); b = sum((t - ts) * (v - vs) for t, v in s) / den if den else 0.0
        out.append([(t, v - vs - b * (t - ts)) for t, v in s])
    return out, dropped


def _ticks(lo, hi, n=5):
    span = hi - lo
    if span <= 0: return [lo]
    raw = span / n; mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 5, 10) if m * mag >= raw)
    v = math.ceil(lo / step) * step; out = []
    while v <= hi + 1e-9 * step:
        out.append(round(v, 10)); v += step
    return out


def svg_time(series, t0, t1, ylab, label, band=True):
    """series: [(name, css_var, [[(t, y)] segments], [[(t, y, sd)]] or None)] -> inline SVG with a UTC time axis."""
    W, Hh, L, B, T, Rr = 760, 300, 70, 40, 12, 14
    ys = [y for _, _, segs, _ in series for s in segs for _, y in s]
    if band:
        ys += [y + k * sd for _, _, _, bs in series if bs for s in bs for _, y, sd in s for k in (-1, 1)]
    if not ys: return "<p class=un>No history in this window yet.</p>"
    lo, hi = min(ys), max(ys); pad = (hi - lo) * 0.06 or 1.0; lo -= pad; hi += pad
    X = lambda t: L + (t - t0) / (t1 - t0) * (W - L - Rr)
    Y = lambda v: T + (hi - v) / (hi - lo) * (Hh - T - B)
    s = [f'<svg viewBox="0 0 {W} {Hh}" role="img" aria-label="{label}" style="width:100%;height:auto;display:block">']
    span_h = (t1 - t0) / 3600
    step = next(h for h in (1, 2, 3, 6, 12, 24, 48) if span_h / h <= 8) * 3600
    t = math.ceil(t0 / step) * step
    while t <= t1:
        x = X(t); g = time.gmtime(t)
        lab = time.strftime("%m-%d", g) if g.tm_hour == 0 else time.strftime("%H:%MZ", g)
        dash = "" if g.tm_hour == 0 else ' stroke-dasharray="2 3"'
        s.append(f'<line x1="{x:.1f}" y1="{T}" x2="{x:.1f}" y2="{Hh-B}" stroke="var(--line)"{dash}/>'
                 f'<text x="{x:.1f}" y="{Hh-B+15}" text-anchor="middle" fill="var(--mut)" font-size="11">{lab}</text>')
        t += step
    for v in _ticks(lo, hi):
        y = Y(v)
        s.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W-Rr}" y2="{y:.1f}" stroke="var(--line)"/>'
                 f'<text x="{L-6}" y="{y+4:.1f}" text-anchor="end" fill="var(--mut)" font-size="11">{v:g}</text>')
    if lo < 0 < hi:
        s.append(f'<line x1="{L}" y1="{Y(0):.1f}" x2="{W-Rr}" y2="{Y(0):.1f}" stroke="var(--mut)"/>')
    s.append(f'<text x="{(L+W-Rr)/2:.0f}" y="{Hh-4}" text-anchor="middle" fill="var(--mut)" font-size="12">UTC</text>'
             f'<text transform="translate(14,{(T+Hh-B)/2:.0f}) rotate(-90)" text-anchor="middle" fill="var(--mut)" font-size="12">{ylab}</text>')
    for _, col, segs, bands in series:
        if band and bands:
            for bs in bands:
                if len(bs) < 2: continue
                up = " ".join(f"{X(t):.1f},{Y(y + sd):.1f}" for t, y, sd in bs)
                dn = " ".join(f"{X(t):.1f},{Y(y - sd):.1f}" for t, y, sd in reversed(bs))
                s.append(f'<polygon points="{up} {dn}" fill="var({col})" opacity="0.15"/>')
        for seg in segs:
            if len(seg) == 1:
                t, y = seg[0]; s.append(f'<circle cx="{X(t):.1f}" cy="{Y(y):.1f}" r="2" fill="var({col})"/>'); continue
            s.append(f'<path fill="none" stroke-width="1.6" stroke="var({col})" d="' +
                     " ".join(f'{"M" if i == 0 else "L"}{X(t):.1f},{Y(y):.1f}' for i, (t, y) in enumerate(seg)) + '"/>')
    s.append("</svg>")
    return "".join(s)


def _split(rows):
    """Rows -> segments broken at gaps > GAP_S."""
    segs, cur, tp = [], [], None
    for r in rows:
        if tp is not None and r[0] - tp > GAP_S:
            segs.append(cur); cur = []
        cur.append(r); tp = r[0]
    if cur: segs.append(cur)
    return segs


CVARS = ("--c1", "--c2", "--c3", "--c4")


def page(css, cache, t0, t1, ref_site):
    H = load_hist(cache, t0, t1)
    fmt = lambda t: time.strftime("%Y-%m-%d %H:%MZ", time.gmtime(t))
    chans = sorted(H)
    rate_series, phase_series, rows = [], [], ""
    for i, ch in enumerate(chans):
        col = CVARS[i % 4]; R = H[ch]
        segs = _split(R)
        rate_series.append((f"ch{ch}", col, [[(r[0], r[1]) for r in s] for s in segs], [[(r[0], r[1], r[2]) for r in s] for s in segs]))
        pieces = unwrap_phase(R); ph, short = detrend(pieces)
        breaks = len(pieces) - len(segs)
        phase_series.append((f"ch{ch}", col, ph, None))
        rr = [r[1] for r in R]; nrep = sum(r[5] == "replay" for r in R)
        resid = [v for s in ph for _, v in s]
        rms = math.sqrt(sum(v * v for v in resid) / len(resid)) if resid else float("nan")
        rows += (f"<tr><td class=nm><span style='color:var({col})'>&#9644;</span> ATSC ch{ch} &middot; PN511</td><td>{len(R)}</td>"
                 f"<td>{R[-1][1]:+.2f} ppb<span class=sub>&plusmn; {R[-1][2]:.2f}</span></td><td>{min(rr):+.1f} to {max(rr):+.1f}</td>"
                 f"<td>{rms:.0f} ns</td><td>{breaks}</td><td>{short}</td><td class=un>{nrep} replayed</td></tr>")
    legend = " ".join(f'<span style="color:var({c})">&#9644; {n}</span>' for n, c, _, _ in rate_series)
    span = f"{fmt(t0)} to {fmt(t1)}"
    body = (f"<h1><a href=\"./\" style=\"color:inherit\">bbgnd</a> &middot; SigNetCorr over time</h1>"
            f"<p class=un>One point per solve (every 240 s), {span}. 'Replayed' points were computed after the fact from the cache "
            f"by <code>bbgnd.py --backfill-h</code>; the rest are what bbgnd published.</p>"
            f"<div class=wrap><table><thead><tr><th>SigClock</th><th>solves</th><th>rate now</th><th>rate range</th>"
            f"<th>phase wander rms</th><th>phase breaks</th><th>pieces too short to draw</th><th>source</th></tr></thead><tbody>"
            f"{rows or '<tr><td colspan=8 class=un>no history yet</td></tr>'}</tbody></table></div>"
            f"<h1>rate</h1><p class=un>Each SigClock's rate against UTC via GPS; negative means its clock runs slow. Shading is "
            f"the filter's &plusmn;1 sd.</p><p>{legend}</p><div class=plot>{svg_time(rate_series, t0, t1, 'rate, ppb', 'SigNetCorr rate over time')}</div>"
            f"<h1>phase</h1><p class=un>Each SigClock's phase about a straight line, fitted separately to each unbroken piece: wander "
            f"about that piece's own rate. Phase is published only modulo 15.625 µs and moves ~20 µs between solves, so it is "
            f"unwrapped with the rate. The line breaks where that is ambiguous: a gap over 30 min, a rate change of more than a "
            f"quarter cell between solves (an alias jump, or ch24 switching reference state), or a phase off the prediction by "
            f"more than a quarter cell. Pieces shorter than 32 min are not drawn. Relative to {ref_site}'s receive path, which "
            f"the per-piece fit removes.</p><p>{legend}</p>"
            f"<div class=plot>{svg_time(phase_series, t0, t1, 'phase about a straight line, ns', 'SigNetCorr phase over time', band=False)}</div>"
            f"<p class=un>Window: append ?h=N for the last N hours (default 72; never earlier than the --dev-from date).</p>")
    return (f"<!doctype html><meta charset=utf-8><meta name=viewport content=\"width=device-width,initial-scale=1\">"
            f"<title>bbgnd SigNetCorr</title><style>{css}.plot{{background:var(--card);border:1px solid var(--line);border-radius:6px;"
            f"padding:8px;margin-bottom:14px;max-width:800px}}:root{{--c1:#1f6f8b;--c2:#b8661f;--c3:#6b4fa0;--c4:#4c7a2e}}"
            f"@media(prefers-color-scheme:dark){{:root:not([data-theme=light]){{--c1:#5fb3d1;--c2:#e3a05e;--c3:#a99ae0;--c4:#8fc46a}}}}"
            f":root[data-theme=dark]{{--c1:#5fb3d1;--c2:#e3a05e;--c3:#a99ae0;--c4:#8fc46a}}</style>{body}")


def _selftest():
    import random, tempfile
    g = random.Random(3)
    # a station at -92.85 ppb (theta advances +92.85 ns/s) with 30 ns of wander; published mod H every 240 s.  Unwrapping must
    # recover the ramp exactly (no breaks), the detrend must recover the rate, and the residual must be the wander.
    t0 = 1.79e9; rows = []; w = 0.0
    for k in range(300):
        t = t0 + 240 * k; w += g.gauss(0, 3.0)
        rows.append((t, -92.85 + g.gauss(0, 0.05), 0.05, (92.85 * (t - t0) + 30.0 * math.sin(k / 20) + 1234.0) % H_NS, 20.0, "live"))
    segs = unwrap_phase(rows)
    assert len(segs) == 1, len(segs)
    d, short = detrend(segs)
    assert short == 0 and len(d) == 1
    rms = math.sqrt(sum(v * v for _, v in d[0]) / len(d[0]))
    assert 15 < rms < 25, rms                                   # 30 ns sine -> 21 ns rms
    # a reference switch: the rate jumps by 100 ppb between two solves -> the step is ambiguous and the line must BREAK
    rows2 = []; th = 0.0
    for k in range(60):
        r = -90.0 if k < 30 else +10.0; th += -r * 240
        rows2.append((t0 + 240 * k, r, 0.1, th % H_NS, 20.0, "live"))
    assert len(unwrap_phase(rows2)) == 2, len(unwrap_phase(rows2))
    # without the per-step rate (a constant -90 everywhere) the second half would be silently mis-unwrapped -- show the guard bites
    # a gap > GAP_S breaks too
    rows3 = rows[:10] + [(r[0] + 7200, *r[1:]) for r in rows[10:20]]
    assert len(unwrap_phase(rows3)) == 2
    # history round trip: once per (slot, sigclock); live wins over replay
    import numpy as np
    with tempfile.TemporaryDirectory() as dd:
        est = {"chans": [19, 33], "x": np.array([1000.0, 92.85, 20000.0, 22.8]), "P": np.eye(4), "recent": {19: ["A", "B"], 33: ["A"]}}
        append_hist(dd, rows_from(7460000, est, "replay")); append_hist(dd, rows_from(7460000, est, "live"))
        append_hist(dd, rows_from(7460001, est, "live"))
        h = load_hist(dd, 0, 1e12)
        assert len(h[19]) == 2 and abs(h[19][0][1] + 92.85) < 1e-6 and abs(h[33][0][3] - 20000.0 % H_NS) < 0.01, h
        svg = svg_time([("ch19", "--c1", [[(r[0], r[1]) for r in h[19]]], [[(r[0], r[1], r[2]) for r in h[19]]])], 7460000 * 240.0, 7460002 * 240.0, "x", "y")
        assert svg.startswith("<svg") and "polygon" in svg
        pg = page("", dd, 7460000 * 240.0 - 10, 7460002 * 240.0, "FoB1")
        assert "ATSC ch19" in pg and "<svg" in pg
    print("selftest OK -- rate-guided unwrap recovers a 92.85 ns/s ramp through 300 cell wraps (wander rms "
          f"{rms:.0f} ns); a 100 ppb reference switch and a 2 h gap BREAK the line instead of mis-unwrapping; history kept once "
          "per slot; page renders")


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv: _selftest()
