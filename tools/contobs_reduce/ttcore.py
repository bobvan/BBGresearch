"""ttcore -- the importable core of tt6 (Survey's tt5 method, generalised by the lead), split out 2026-11-08 so the causal
per-host reducer tools/pn511c.py maps a segment with EXACTLY tt6's arithmetic.  No math changed in the split: tt6.py imports
everything below and must reproduce its pre-split output byte for byte on the run5 replay (the regression gate in the
commit that made this file).

Module globals: T_REF (host/PHC times are kept relative to it; tt6 sets it from --t-ref), NOGATE (tt6's --nogate).
Constants: RS (ATSC symbol rate), TF (field period), P (comb cell, 1/64000 s)."""
import numpy as np, json, os, sys
from numpy.lib.stride_tricks import sliding_window_view as sw

T_REF = 1791770000.0   # all host/PHC times are kept RELATIVE to this (float64 Unix epoch quantizes at 238 ns)
NOGATE = False
RS = 4.5e6 * 684 / 286; TF = 313 * 832 / RS; P = 1 / 64000.0
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))


def pilot_loader(d, m):
    """Returns f(lo, hi) -> (npi, unwrapped pilot phase WITHOUT the fixed-mix term), for whichever pilot the run has."""
    FS = m['FS']
    if os.path.exists(d + 'pilot500.c64'):                       # v6: NCO-tracked; rebuild from the exact per-chunk state
        from contobs import pilot_phase
        C = [json.loads(l) for l in open(d + 'chunks.jsonl')]
        gi, ph = pilot_phase(np.fromfile(d + 'pilot500.c64', np.complex64), C, m['CHUNK'])
        def f(lo, hi):
            k = (gi >= lo) & (gi < hi); return gi[k], ph[k] - ph[k][0]
        return f, 'pilot500.c64 (v6 NCO)'
    if os.path.exists(d + 'pilot_dec8.c64'):                     # replay working copy: v5's 4 kHz averaged over 8
        p = np.memmap(d + 'pilot_dec8.c64', np.complex64, 'r'); DE = m['DEC'] * 8
        def f(lo, hi):
            i0 = int(lo // DE); i1 = int(hi // DE); return (np.arange(i0, i1) + 0.5) * DE, np.unwrap(np.angle(np.asarray(p[i0:i1]).astype(np.complex128)))
        return f, 'pilot_dec8.c64 (500 Hz)'
    p = np.memmap(d + 'pilot.c64', np.complex64, 'r'); DE = m['DEC']
    def f(lo, hi):
        i0 = int(lo // DE); i1 = int(hi // DE); return (np.arange(i0, i1) + 0.5) * DE, np.unwrap(np.angle(np.asarray(p[i0:i1]).astype(np.complex128)))
    return f, 'pilot.c64 (4 kHz)'


def jl(p): return [json.loads(l) for l in open(p)]
def wrap(v): return (v + P / 2) % P - P / 2
def gate(t, r):
    c = np.polyfit(t - t[0], r, 1); res = r - np.polyval(c, t - t[0])
    med = np.median(sw(np.pad(res, 20, mode='edge'), 41), axis=1); dev = res - med; mad = 1.4826 * np.median(np.abs(dev))
    return np.abs(dev) < 3 * mad


def uhf_segments(n0, mode, drops):
    """tt6's UHF stretches: chunk-index pairs [a, b] of contiguous uhf chunks, broken at non-uhf chunks and reported drops."""
    segs = []; cur = None
    for i in range(len(n0)):
        if mode[i] != 'uhf' or n0[i] in drops:
            if cur is not None: segs.append(cur); cur = None
            if mode[i] == 'uhf': cur = [i, i]
        else: cur = [i, i] if cur is None else [cur[0], i]
    if cur is not None: segs.append(cur)
    return segs


def tie_gate(ties):
    """tt6's tie quality gate (fixed 10-16 after seeing ONLY tie diagnostics, before any closure or TDEV): the four chunks of an
    epoch must agree to 5 ns about their line, and the full-window phase-vs-frequency residual must be < 0.05 rad."""
    return [] if NOGATE else [t for t in ties if max(abs(v) for v in t['chunk_dev_ns']) > 5 or t['rms_rad'] > 0.05]


def map_segment(ctx, a, b):
    """tt6's per-segment map for the UHF stretch of chunk rows a..b (indices into ctx['n0']).  ctx: m, FS, nom, dmix, PL (pilot
    f(lo, hi)), n0, th (host time - T_REF per chunk), R (retunes before a sample), drops, g/far/rel (fields), ties (gated,
    sorted), ti (their iref), h.  Returns the segment record, or None (too short / too few fields / gate), printing as tt6."""
    m = ctx['m']; FS = ctx['FS']; DEC = m['DEC']; nom = ctx['nom']; dmix = ctx['dmix']; PL = ctx['PL']; n0 = ctx['n0']; th = ctx['th']
    R = ctx['R']; g = ctx['g']; far = ctx['far']; rel = ctx['rel']; ties = ctx['ties']; ti = ctx['ti']; h = ctx['h']; drops = ctx['drops']
    Tn = TF * FS
    lo = n0[a] + FS; hi = n0[b] + m['CHUNK'] - FS
    if hi - lo < 30 * FS: return None
    sel = (g > lo) & (g < hi) & (far == 0) & (rel == 0); gg = g[sel]
    if gg.size < 500: return None
    npi, ph = PL(lo, hi)
    if npi.size > 1: DEC = float(npi[1] - npi[0])            # raw samples per pilot sample (W below counts pilot samples)
    ph = ph + 2 * np.pi * dmix * npi / FS; xpp = -ph / (2 * np.pi * nom)
    k = np.r_[0, np.cumsum(np.round(np.diff(gg) / Tn))]; xf = (gg - gg[0] - k * Tn) / FS
    xp = np.interp(gg, npi, xpp); r = xf - xp
    th_g = np.interp(gg, n0, th); keep = gate(th_g, r)
    if keep.sum() < 500: print(f'   {h}: segment at n0 {lo:.0f} kept {keep.sum()}/{keep.size} after the gate -- skipped'); return None
    gg, xp, th_g = gg[keep], xp[keep], th_g[keep]
    Rs = R(gg[0]); assert R(gg[-1]) == Rs, 'retune inside a segment'
    # bracketing ties (adjacent epochs only)
    ia = np.searchsorted(ti, lo) - 1; ib = np.searchsorted(ti, hi)
    ta = ties[ia] if ia >= 0 and lo - ti[ia] < 40 * FS else None
    tb = ties[ib] if ib < len(ties) and ti[ib] - hi < 40 * FS else None
    W = int(20 * FS / DEC)
    fa = np.polyfit(npi[:W] - npi[0], xpp[:W], 1); fb = np.polyfit(npi[-W:] - npi[-1], xpp[-W:], 1)
    xp_at = lambda n, side: np.polyval(fa, n - npi[0]) if side == 'a' else np.polyval(fb, n - npi[-1])
    rec = dict(gg=gg, sf=(gg + 2 * Rs) / FS, xp=xp, th=th_g, Rs=Rs, lo=lo, hi=hi,
               eps_pilot=float(np.polyfit(npi - npi[0], xpp, 1)[0] * FS),
               eps_pilot_ends=(float(fa[0] * FS), float(fb[0] * FS)))      # added for pn511c's causal nu prior; tt6 does not read it
    for side, t in (('a', ta), ('b', tb)):
        if t is None: rec[side] = None; continue
        assert R(t['iref']) == Rs + (-1 if side == 'a' else 1), (h, side, R(t['iref']), Rs)
        s_ = (t['iref'] + 2 * R(t['iref'])) / FS
        rec[side] = dict(s=s_, y=s_ - xp_at(t['iref'], side), tau=t['tau_ns'] * 1e-9, th=float(np.interp(t['iref'], n0, th)),
                         eps_tie=t['eps_tie_ppm'] * 1e-6, rise=t.get('sdp0_rise_sample'), iref=t['iref'], snr=t['snr_med_db'])
    # a drop is REPORTED after the loss (stall detector): a segment ending within 60 s before a report may hold the
    # lost samples, and a loss of ~whole comb cells aliases past the wrapped closure (NewHat 03:53-03:58Z 10-12,
    # 285 cells) -- drop such segments and break the chain (post-hoc rule, 10-16)
    if any(0 <= dn - hi < 60 * FS for dn in drops): rec['drop_after'] = True
    return rec


def site(h, cfg):
    d = cfg['run'] + '/'; m = json.load(open(d + 'meta.json')); FS = m['FS']; nom = m['pilot_nominal_hz']
    dmix = m['pilot_mix_hz'] - m['pilot_mix_nominal_hz']
    PL, plname = pilot_loader(d, m); C = jl(d + 'chunks.jsonl'); E = jl(d + 'events.jsonl'); print(f'   {h}: pilot from {plname}')
    n0 = np.array([c['n0'] for c in C]); th = np.array([c['t'] for c in C]) - T_REF; mode = np.array([c.get('mode', 'uhf') for c in C])
    trans_hi = np.sort([e['hi'] for e in E if e['ev'] == 'transition'])
    R = lambda n: np.searchsorted(trans_hi, n, 'right')
    drops = set(e['n0'] for e in E if e['ev'] == 'drop' and e['n0'] != 31 * m['CHUNK'])   # 31*CHUNK = detector artefact (cmc5)
    segs = uhf_segments(n0, mode, drops)
    F = jl(d + 'fields.jsonl'); g = np.array([f['g'] for f in F]); far = np.array([f.get('far', 0) for f in F]); rel = np.array([f.get('relock', 0) for f in F])
    _all = jl(cfg['tie']); _sk = [r for r in _all if 'skip' in r]
    print(f"   {h}: tie rows {len(_all)}, SKIPPED {len(_sk)} (before the gate)" + (": " + "; ".join(sorted({r['skip'][:60] for r in _sk})) if _sk else ""))
    ties = sorted([r for r in _all if 'skip' not in r], key=lambda r: r['iref'])
    bad = tie_gate(ties)
    print(f"   {h}: tie gate drops {len(bad)}/{len(ties)}: " + ', '.join(f"n0 {t['n0']} (chunks {max(abs(v) for v in t['chunk_dev_ns']):.0f} ns, rms {t['rms_rad']:.2f})" for t in bad))
    ties = [t for t in ties if t not in bad]; ti = np.array([t['iref'] for t in ties])
    ctx = dict(m=m, FS=FS, nom=nom, dmix=dmix, PL=PL, n0=n0, th=th, R=R, drops=drops, g=g, far=far, rel=rel, ties=ties, ti=ti, h=h)
    out = []
    for a, b in segs:
        rec = map_segment(ctx, a, b)
        if rec is not None: out.append(rec)
    return m, out, ties


def nu_scan(S):
    pr = [(s['b']['tau'] - s['a']['tau'] - (s['b']['y'] - s['a']['y']), s['b']['s'] - s['a']['s']) for s in S if s['a'] and s['b']]
    D, L = np.array(pr).T
    grid = np.arange(-300e-9, 300e-9, 0.002e-9)
    cost = np.array([np.median(np.abs(wrap(D - v * L))) for v in grid])
    o = np.argsort(cost); best = grid[o[0]]
    # runner-up outside +-1 ppb of the best
    ru = next(grid[j] for j in o if abs(grid[j] - best) > 1e-9)
    return best, cost[o[0]], ru, cost[np.searchsorted(grid, ru)], D, L


def tdev(x, tau0, ns):
    out = {}
    for n in ns:
        N = x.size
        if N < 3 * n + 1: continue
        c = np.r_[0, np.cumsum(x)]
        # second difference of n-averages: sum_{i=j}^{j+n-1} (x[i+2n] - 2x[i+n] + x[i])
        s = (c[2 * n + n:N + 1] - c[2 * n:N + 1 - n]) - 2 * (c[n + n:N + 1 - n] - c[n:N + 1 - 2 * n]) + (c[n:N + 1 - 2 * n] - c[0:N + 1 - 3 * n])
        out[n] = (np.sqrt(np.mean(s ** 2) / (6 * n ** 2)), s.size)
    return out


def ext_series(path, nstate=False):
    """e = PHC - GNSS = -phase_ns.  nstate (NewHat, pre-registered 10-16): keep only glitch=0 rows with tm2_latency_ms < 500."""
    t = []; ph = []; md = []; use = []
    for l in open(path):
        if l.startswith('#'): continue
        a = l.strip().split(',')
        if len(a) < 4: continue
        if len(a) > 8:   # full bbgld extint row
            t.append(float(a[0]) - T_REF); ph.append(-float(a[1]) * 1e-9); md.append(a[7])
            try: lat = float(a[9]); gl = a[16]
            except (ValueError, IndexError): lat, gl = np.nan, '?'
            use.append((not nstate) or (gl == '0' and lat < 500))
        else:            # trimmed run5 file: t,phase,applied,mode
            t.append(float(a[0]) - T_REF); ph.append(-float(a[1]) * 1e-9); md.append(a[3]); use.append(True)
    t = np.array(t); ph = np.array(ph); md = np.array(md); use = np.array(use)
    bad = t[md != 'LOCKED']
    return t[use], ph[use], bad


def e_at(ext, tt):
    t, ph, _ = ext; out = []
    for x in np.atleast_1d(tt):
        k = (t > x - 5.5) & (t < x + 5.5)
        out.append(np.mean(ph[k]) if k.sum() >= 5 else np.nan)     # MEAN over +-5 s (the 10-16 median rule was retracted before use)
    return np.array(out)


def chain_step(T, s, nu, h, anchor=None):
    """One step of tt6's tie chain for segment s (which has both ties).  T: {iref: absolute PHC time of that tie}.  Returns
    (status, Ta, w, new_block) with status 'drop_after' | 'closure' | 'ok'; on 'ok' T[b] is set.  A tie not yet in T starts a
    new block, anchored by anchor(a) if given, else tt6's host-time anchor (to ~ms; the cell arbitrary per block)."""
    a, b = s['a'], s['b']; new_block = False
    if s.get('drop_after'):
        print(f'   {h}: segment at th {s["th"][0]:.0f} ends <60 s before a drop report -- dropped, chain broken'); T.pop(b['iref'], None)
        return 'drop_after', None, None, False
    if a['iref'] in T: Ta = T[a['iref']]
    else:
        new_block = True
        Ta = anchor(a) if anchor is not None else a['tau'] + P * np.round((a['th'] - a['tau']) / P)     # absolute to ~ms via host time; the cell is arbitrary per block
        T[a['iref']] = Ta
    dy = b['y'] - a['y']; L = b['s'] - a['s']; w = wrap(b['tau'] - a['tau'] - dy - nu * L)
    if abs(w) > 1e-6:      # a segment holding a sample-loss drop: its sample count is broken; drop it and break the chain
        print(f'   {h}: segment at th {s["th"][0]:.0f} closure {w*1e9:.0f} ns -- dropped'); T.pop(b['iref'], None)
        return 'closure', Ta, w, new_block
    Tb = Ta + dy + nu * L + w
    if b['iref'] in T and abs(T[b['iref']] - Tb) > 1e-12: print('chain conflict', h, b['iref'])
    T[b['iref']] = Tb
    return 'ok', Ta, w, new_block


def field_times(s, Ta, w, nu):
    """tt6's per-field PHC time for an ok segment: t_f = y + nu*s' + (Ta - y_a - nu*s'_a) + w*(s' - s'_a)/L."""
    a, b = s['a'], s['b']; L = b['s'] - a['s']
    y = s['sf'] - s['xp']
    return y + nu * s['sf'] + (Ta - a['y'] - nu * a['s']) + w * (s['sf'] - a['s']) / L
