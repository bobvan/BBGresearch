#!/usr/bin/env python3
"""bbgnd_dev -- deviation plots for bbgnd's web page (Bob, 2026-10-11: "add deviation plots to the bbgnd web UI").

For each PAIR of clocks and each ATSC channel both observe, the common-view difference D = y_A - y_B per 240 s slot cancels
the station's own clock.  D = (A's PHC - B's PHC) + per-site receive terms + a constant.  While both clocks are on GNSS, its
ADEV/TDEV show the broadcast link's noise plus the two GNSS servos' difference -- NOT either clock free-running.  The page
says so.  Method as in docs/measurements/2026-10-11-fob0-fob1-common-view-deviations.md and tools/cvdev.py:

  * y is folded mod 15.625 us, so a station's drift rate is known only modulo 15625/240 = 65.1 ns/s from 240 s
    differences.  The two sites' sessions do not always start together (MadHat runs 15 s late behind watermark-proof),
    and the drift times that start-time difference must be removed with the UNALIASED rate: the wrong alias adds
    65.1 ns/s x 15 s = 911 ns to every late session (CLAUDE.md, *fit a RATE from a WRAPPED observable*).  The alias is
    chosen as the one that makes D flattest (smallest median slot-to-slot step).
  * A channel is USED only if both sites see the same median drift rate (within 1 ns/s).  ch24 fails this for FoB0/FoB1,
    but NOT because the sites see different clocks: it is one transmitter whose reference switches between two states
    (Survey, 2026-10-11), and the medians of a bimodal rate differ with the proportions.  Segmenting by state (the pilot
    frequency steps ~50 Hz with it) would bring it back; until then the page says why it is left out.
  * D is unwrapped slot to slot; ADEV (overlapping) and TDEV (from m-averaged phases) skip any term touching a missing
    slot, so a gap never silently shortens tau.
  * Only slots where BOTH clocks were GNSS-good (bbgnd's own exclusions and heartbeat history) are used.

Pure functions; the SVG is drawn here so the page needs no JavaScript and no charting library.
    python3 bbgnd_dev.py --selftest
"""
import csv, math, os, statistics as S, sys

HALF_NS = 15625.0
TAU0 = 240.0
ALIAS_NS_S = HALF_NS / TAU0
wrap = lambda x: (x + HALF_NS / 2) % HALF_NS - HALF_NS / 2


def load_obs(path, t0, t1, good=None, clock=None):
    """{(slot, ch): (t_session_start, y_ns)} for detected, epoch-consistent rows in [t0, t1)."""
    out = {}
    if not os.path.exists(path):
        return out
    for r in csv.DictReader(open(path)):
        try:
            if r.get("detected") != "1" or r.get("epoch_ok", "1") not in ("1", ""): continue
            t = float(r["t_session_start"])
            if not t0 <= t < t1: continue
            if good is not None and not good(clock, t): continue
            out[(int(r["slot240"]), int(r["channel"]))] = (t, float(r["y_ns"]))
        except (KeyError, ValueError):
            continue
    return out


def base_rate(obs, ch):
    """Drift of y in ns/s from 240 s pairs, inside the unaliased window (-32.5, +32.5) ns/s."""
    R = sorted(v for k, v in obs.items() if k[1] == ch)
    r = [wrap(y1 - y0) / (t1 - t0) for (t0, y0), (t1, y1) in zip(R, R[1:]) if 235 < t1 - t0 < 245]
    return S.median(r) if len(r) >= 20 else None


def _unwrap(vals):
    u, p = [], None
    for x in vals:
        if p is not None: x = p + wrap(x - p)
        u.append(x); p = x
    return u


def common_view(A, B, ch, agree_ns_s=1.0):
    """Returns dict(ch, common, why, rate, slots, D) for one channel of one pair."""
    ra, rb = base_rate(A, ch), base_rate(B, ch)
    out = {"ch": ch, "common": False, "rate": None, "slots": [], "D": [], "ra": ra, "rb": rb}
    if ra is None or rb is None:
        out["why"] = "too few sessions at one site"; return out
    if abs(ra - rb) > agree_ns_s:
        # NOT necessarily different clocks (Survey, 2026-10-11): ch24 is ONE transmitter whose reference switches between two
        # states; per-site medians of a bimodal rate differ with the proportions.  Excluded until segmented by state.
        out["why"] = (f"the sites' median drifts differ ({ra:+.1f} vs {rb:+.1f} ns/s): a different clock, or a station "
                      f"whose reference switches state (ch24 does); not used until segmented by state"); return out
    slots = sorted(s for s, c in A if c == ch and (s, ch) in B)
    if len(slots) < 30:
        out["why"] = "too few common sessions"; return out
    base = (ra + rb) / 2; best = None
    for k in (-3, -2, -1, 0, 1, 2, 3):
        r = base + k * ALIAS_NS_S
        u = _unwrap([wrap(A[(s, ch)][1] - B[(s, ch)][1] - r * (A[(s, ch)][0] - B[(s, ch)][0])) for s in slots])
        step = S.median(abs(b - a) for a, b in zip(u, u[1:]))
        if best is None or step < best[0]: best = (step, r, u)
    _, r, u = best
    out.update(common=True, rate=r, slots=slots, D=u, why="",
               big_steps=sum(abs(b - a) > 2000 for a, b in zip(u, u[1:])))
    return out


def deviations(slots, D, tau0=TAU0, min_terms=8):
    """Gap-aware overlapping ADEV and TDEV of phase D (ns) on the slot grid.  [(tau_s, adev, tdev_ns, n_terms)]."""
    if not slots: return []
    g0 = slots[0]; x = [None] * (slots[-1] - g0 + 1)
    for s, v in zip(slots, D): x[s - g0] = v
    out, m = [], 1
    while 2 * m < len(x):
        d2 = [x[i + 2 * m] - 2 * x[i + m] + x[i] for i in range(len(x) - 2 * m) if None not in (x[i], x[i + m], x[i + 2 * m])]
        if len(d2) < min_terms: break
        tau = m * tau0; adev = math.sqrt(S.fmean(v * v for v in d2) / (2 * tau * tau)) * 1e-9
        avg = [None if None in x[i:i + m] else sum(x[i:i + m]) / m for i in range(len(x) - m + 1)]
        dd = [avg[i + 2 * m] - 2 * avg[i + m] + avg[i] for i in range(len(avg) - 2 * m) if None not in (avg[i], avg[i + m], avg[i + 2 * m])]
        tdev = math.sqrt(S.fmean(v * v for v in dd) / 6) if len(dd) >= min_terms else None
        out.append((tau, adev, tdev, len(d2)))
        m = max(m + 1, int(m * 1.6))
    return out


SUP = {2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶"}


def svg_loglog(curves, key, ylab, ymin, ymax, label):
    """curves: [(name, css_var, rows)]; key 1 = ADEV, 2 = TDEV.  Inline SVG coloured from the page's CSS variables."""
    W, H, L, B, T, Rr = 640, 300, 64, 40, 12, 12
    xmin, xmax = 1e2, 1e6
    lg = math.log10
    X = lambda t: L + (lg(t) - lg(xmin)) / (lg(xmax) - lg(xmin)) * (W - L - Rr)
    Y = lambda v: T + (lg(ymax) - lg(max(min(v, ymax), ymin))) / (lg(ymax) - lg(ymin)) * (H - T - B)
    s = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{label}" style="width:100%;height:auto;display:block">']
    for e in range(2, 7):
        x = X(10 ** e)
        s.append(f'<line x1="{x:.1f}" y1="{T}" x2="{x:.1f}" y2="{H-B}" stroke="var(--line)"/>'
                 f'<text x="{x:.1f}" y="{H-B+15}" text-anchor="middle" fill="var(--mut)" font-size="11">10{SUP[e]} s</text>')
    for lab, t in (("1 h", 3600), ("1 d", 86400)):
        x = X(t); s.append(f'<line x1="{x:.1f}" y1="{T}" x2="{x:.1f}" y2="{H-B}" stroke="var(--mut)" stroke-dasharray="4 3"/>'
                           f'<text x="{x+3:.1f}" y="{T+11}" fill="var(--mut)" font-size="11">{lab}</text>')
    e = math.floor(lg(ymin))
    while 10 ** e <= ymax * 1.0001:
        for mult in (1, 2, 5):
            v = mult * 10 ** e
            if ymin <= v <= ymax:
                y = Y(v); lab = (f"{v:g}" if key == 2 else (f"1e{e}" if mult == 1 else f"{mult}e{e}"))
                s.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W-Rr}" y2="{y:.1f}" stroke="var(--line)"{"" if mult == 1 else " stroke-dasharray=\"2 3\""}/>'
                         f'<text x="{L-6}" y="{y+4:.1f}" text-anchor="end" fill="var(--mut)" font-size="11">{lab}</text>')
        e += 1
    s.append(f'<text x="{(L+W-Rr)/2:.0f}" y="{H-4}" text-anchor="middle" fill="var(--mut)" font-size="12">averaging time τ</text>'
             f'<text transform="translate(13,{(T+H-B)/2:.0f}) rotate(-90)" text-anchor="middle" fill="var(--mut)" font-size="12">{ylab}</text>')
    for name, col, rows in curves:
        pts = [(r[0], r[key]) for r in rows if r[key]]
        if not pts: continue
        s.append('<path fill="none" stroke-width="2" stroke="var(' + col + ')" d="' +
                 " ".join(f'{"M" if i == 0 else "L"}{X(t):.1f},{Y(v):.1f}' for i, (t, v) in enumerate(pts)) + '"/>')
        s += [f'<circle cx="{X(t):.1f}" cy="{Y(v):.1f}" r="3" fill="var({col})"/>' for t, v in pts]
    s.append("</svg>")
    return "".join(s)


COLS = ("--c1", "--c2", "--c3", "--c4")


def page(css, cache, clocks, sites, t0, t1, good=None, channels=(19, 24, 33)):
    """The /deviations page for every pair of clocks with a cache file."""
    import itertools, time as _t
    fmt = lambda t: _t.strftime("%Y-%m-%d %H:%MZ", _t.gmtime(t))
    obs = {c: load_obs(os.path.join(cache, f"{c}-obs-rtcm.csv"), t0, t1, good, c) for c in clocks}
    parts = []
    for a, b in itertools.combinations(sorted(c for c in clocks if obs[c]), 2):
        res = [common_view(obs[a], obs[b], ch) for ch in channels]
        used = [r for r in res if r["common"]]
        curves = [(f"ch{r['ch']}", COLS[i % 4], deviations(r["slots"], r["D"])) for i, r in enumerate(used)]
        rows = ""
        for r in res:
            pill = '<span class="pill ok">common</span>' if r["common"] else '<span class="pill warn">not used</span>'
            n = str(len(r["slots"])) if r["common"] else "&mdash;"
            rate = "" if r["rate"] is None else "%+.2f ns/s" % r["rate"]
            why = r["why"] or (("%d steps over 2 µs" % r["big_steps"]) if r.get("big_steps") else "")
            rows += ("<tr><td class=nm>ch%d</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>"
                     "<td style='text-align:left' class=un>%s</td></tr>"
                     % (r["ch"], pill, n, rate, _cell(curves, r, 240, 1, "{:.1e}"), _cell(curves, r, 240, 2, "{:.0f} ns"), why))
        legend = " ".join(f'<span style="color:var({c})">&#9644; {n}</span>' for n, c, _ in curves)
        body = (f"<h1>{a} ({sites.get(a, '')}) &minus; {b} ({sites.get(b, '')})</h1>"
                f"<p>Common-view difference per 240 s session, {fmt(t0)} to {fmt(t1)}, slots where both clocks were GNSS-good.</p>"
                f"<div class=wrap><table><thead><tr><th>channel</th><th>status</th><th>sessions</th><th>drift removed</th>"
                f"<th>ADEV 240 s</th><th>TDEV 240 s</th><th>note</th></tr></thead><tbody>{rows}</tbody></table></div>")
        if curves:
            body += (f"<p>{legend}</p><div class=plot>{svg_loglog(curves, 1, 'ADEV σ_y(τ)', 1e-13, 1e-8, 'ADEV of the common-view difference')}</div>"
                     f"<div class=plot>{svg_loglog(curves, 2, 'TDEV σ_x(τ), ns', 1, 1000, 'TDEV of the common-view difference')}</div>")
        parts.append(body)
    if not parts:
        parts.append("<p>No pair of clocks has observations in this window yet.</p>")
    note = ("<p class=un>What this measures: D = (one clock's PHC &minus; the other's) + per-site receive delays + a constant. "
            "Both clocks are steered to GNSS, so these curves show the broadcast link's noise plus the difference between the "
            "two GNSS servos, not either clock running free. A channel is used only if both sites see the same station drift; "
            "drift is removed with the unaliased rate, because the sites' sessions do not always start together.</p>")
    return (f"<!doctype html><meta charset=utf-8><meta name=viewport content=\"width=device-width,initial-scale=1\">"
            f"<title>bbgnd deviations</title><style>{css}.plot{{background:var(--card);border:1px solid var(--line);border-radius:6px;"
            f"padding:8px;margin-bottom:14px;max-width:760px}}:root{{--c1:#1f6f8b;--c2:#b8661f;--c3:#6b4fa0;--c4:#4c7a2e}}"
            f"@media(prefers-color-scheme:dark){{:root:not([data-theme=light]){{--c1:#5fb3d1;--c2:#e3a05e;--c3:#a99ae0;--c4:#8fc46a}}}}"
            f":root[data-theme=dark]{{--c1:#5fb3d1;--c2:#e3a05e;--c3:#a99ae0;--c4:#8fc46a}}</style>"
            f"<h1><a href=\"./\" style=\"color:inherit\">bbgnd</a> &middot; deviations</h1>{note}{''.join(parts)}"
            f"<p class=un>Window: append ?h=N for the last N hours (default 72; never earlier than the --dev-from date).</p>")


def _cell(curves, r, tau, k, f):
    if not r["common"]: return "&mdash;"
    for n, _, rows in curves:
        if n == f"ch{r['ch']}":
            for row in rows:
                if abs(row[0] - tau) < 1 and row[k]: return f.format(row[k])
    return "&mdash;"


def _selftest():
    import random
    g = random.Random(4)
    # two sites, one station drifting +92.85 ns/s in y, white PM 50 ns per site; site B sometimes 15 s late; ch24's station
    # differs between the sites (a different clock).  The right alias must be found, ADEV/TDEV must match white PM theory,
    # and the different-clock channel must be refused.
    A, B = {}, {}; t0 = 1.8e9; sig = 50.0
    for k in range(2000):
        s = int(t0 // 240) + k; ta = s * 240.0; tb = ta + (15.0 if k % 5 == 0 else 0.0)
        for ch, ra, rb in ((19, 92.85, 92.85), (24, 13.2, -9.8)):
            A[(s, ch)] = (ta, (ra * ta + g.gauss(0, sig)) % HALF_NS)
            B[(s, ch)] = (tb, (rb * tb + 300.0 + g.gauss(0, sig)) % HALF_NS)
    c19 = common_view(A, B, 19); c24 = common_view(A, B, 24)
    assert c19["common"] and abs(c19["rate"] - 92.85) < 0.5, c19["rate"]
    assert not c24["common"] and "median drifts differ" in c24["why"], c24
    rows = deviations(c19["slots"], c19["D"])
    sd = sig * math.sqrt(2)                                   # D's white PM
    adev240, tdev240 = rows[0][1], rows[0][2]
    assert abs(adev240 / (math.sqrt(3) * sd / 240 * 1e-9) - 1) < 0.1, adev240
    assert abs(tdev240 / sd - 1) < 0.1, tdev240
    # a gap must not shorten tau: punch a hole and require the same tau grid
    sl, D = c19["slots"], c19["D"]; keep = [i for i in range(len(sl)) if not 500 <= i < 600]
    rows_g = deviations([sl[i] for i in keep], [D[i] for i in keep])
    assert [r[0] for r in rows_g[:5]] == [r[0] for r in rows[:5]]
    svg = svg_loglog([("ch19", "--c1", rows)], 1, "ADEV", 1e-13, 1e-8, "t")
    assert svg.startswith("<svg") and "<path" in svg
    print(f"selftest OK -- alias found ({c19['rate']:+.2f} ns/s with sessions 15 s late), a channel whose drift differs between sites refused, "
          f"white PM gives ADEV(240 s) {adev240:.2e} (theory {math.sqrt(3)*sd/240*1e-9:.2e}) and TDEV {tdev240:.1f} ns (theory {sd:.1f}), "
          f"a gap leaves the tau grid unchanged")


if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest()
