"""tt6 -- two-site time transfer against each host's PHC: Survey's tt5 (2026-10-16, run5; pre-registered in her agenda),
GENERALISED by the lead (2026-10-18) for v6 standing runs and the holdover replay.  The method is tt5's, unchanged; the
differences are plumbing only, and each is checked by reproducing tt5's published run5 TDEV table (see --check):
  * sites, run directories, tie files and EXTINT files come from the command line / environment, not hard-coded paths;
  * the pilot can be v5's 4 kHz pilot.c64, a 500 Hz average of it (pilot_dec8.c64, the replay's working copy), or v6's
    NCO-tracked pilot500.c64 (rebuilt with contobs.pilot_phase from the per-chunk NCO state -- never unwrapped alone);
  * a v6 ties.jsonl is read as is (its primary window is the FIXED chunks 4-7, run5's); rows with "skip" are dropped;
  * --save writes the per-field E/D series (de-meaned, plus the host time) for the replay.

--- tt5's own description follows ---
run5 two-site time transfer against each host's PHC (Survey, 2026-10-16; pre-registered in NOTES/survey-agenda.md).
Per site: corrected sample index n' = n + 2*R(n) (R = tuner retunes before n; exactly 2 samples lost per retune);
UHF segments as cmc5 (breaks at epochs and reported drops, 1 s margins, far/relock dropped, 3xMAD gate on CMC);
pilot time x_p (dongle clock against the carrier, constant per segment); y(s') = s' - x_p.
PHC map per segment j between ties a,b:  t(s') = y_j(s') + nu*s' + C_j + w_j*(s'-s'_a)/(s'_b-s'_a)
  tau_k (comb, mod P = 15.625 us) fixes T at each tie; nu (PHC-minus-carrier rate, one per site) by periodogram over the
  wrapped closures; w_j = wrapped closure, spread linearly so the map passes through both ties.
D = t_NH(field) - t_MH(field) for the same transmitted field (id from host time, which is ~ms).  THE MEAN OF D IS NEVER
PRINTED (FoB1 geometry): only de-meaned statistics.  E = D - (e_NH - e_MH), e = EXTINT phase_ns (PHC - GNSS) at the
ties, interpolated like the map.
usage (tt5's layout): TT5_DIR=<dir with r5_<site>/ and tt/> tt6.py [--checks-only] [--nogate] [--save OUT.npz]
usage (any runs):      tt6.py --site NAME=RUNDIR,TIEFILE,EXTINTCSV --site NAME2=... (--nstate NAME | --no-nstate) [--t-ref UNIX] [--save OUT.npz]
                       (the FIRST --site is "A" in D = t_A - t_B; tt5 had A = NewHat, B = MadHat)"""
import numpy as np, json, os, sys
from numpy.lib.stride_tricks import sliding_window_view as sw
SP = os.environ.get('TT5_DIR', os.getcwd())   # holds r5_<site>/ and tt/tie_<site>.jsonl
T_REF = 1791770000.0   # all host/PHC times are kept RELATIVE to this (float64 Unix epoch quantizes at 238 ns)
RS = 4.5e6 * 684 / 286; TF = 313 * 832 / RS; P = 1 / 64000.0
SITES = {'MadHat': dict(run=f'{SP}/r5_MadHat', tie=f'{SP}/tt/tie_MadHat.jsonl', ext=os.path.expanduser('~/bbg-tt/run5-phc/MadHat-extint-run5.csv')),
         'NewHat': dict(run=f'{SP}/r5_NewHat', tie=f'{SP}/tt/tie_NewHat.jsonl', ext=os.path.expanduser('~/bbg-tt/run5-phc/NewHat-extint-run5.csv'))}
ORDER = ('NewHat', 'MadHat')                                     # tt5: D = t_NewHat - t_MadHat
_a = sys.argv
if '--site' in _a:
    SITES = {}; ORDER = []
    for k in [i for i, v in enumerate(_a) if v == '--site']:
        nm, rest = _a[k + 1].split('=', 1); run_, tie_, ext_ = rest.split(','); SITES[nm] = dict(run=run_, tie=tie_, ext=ext_); ORDER.append(nm)
    ORDER = tuple(ORDER); assert len(ORDER) == 2, ORDER
if '--t-ref' in _a: T_REF = float(_a[_a.index('--t-ref') + 1])
# --nstate NAME: apply the pre-registered NewHat EXTINT filter (glitch=0, tm2_latency < 500 ms) to that site.  ext_series has
# carried the filter since fb207d4, but NOTHING EVER SWITCHED IT ON (cfg 'nstate' was never set): a safeguard that never fired.
# run5 was unaffected because its trimmed EXTINT files take the short-row path.  On the 10-22 pair the full bbgld files let
# NewHat's TP1 +10 ms strays (ok=1, latency >= 500 ms, 1,412 rows) into E: per-field sd 525 us (the lead, 2026-10-23).  So
# --site mode now REQUIRES an explicit choice.
for k in [i for i, v in enumerate(_a) if v == '--nstate']: SITES[_a[k + 1]]['nstate'] = True
if '--site' in _a and '--nstate' not in _a and '--no-nstate' not in _a:
    sys.exit("--site mode: pass --nstate NAME for each site whose F9T logs TP1 strays (NewHat), or --no-nstate to say none does")
SAVE = _a[_a.index('--save') + 1] if '--save' in _a else None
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


T_END = {}
def jl(p): return [json.loads(l) for l in open(p)]
def wrap(v): return (v + P / 2) % P - P / 2
def gate(t, r):
    c = np.polyfit(t - t[0], r, 1); res = r - np.polyval(c, t - t[0])
    med = np.median(sw(np.pad(res, 20, mode='edge'), 41), axis=1); dev = res - med; mad = 1.4826 * np.median(np.abs(dev))
    return np.abs(dev) < 3 * mad
def site(h, cfg):
    d = cfg['run'] + '/'; m = json.load(open(d + 'meta.json')); FS = m['FS']; DEC = m['DEC']; nom = m['pilot_nominal_hz']
    dmix = m['pilot_mix_hz'] - m['pilot_mix_nominal_hz']
    PL, plname = pilot_loader(d, m); C = jl(d + 'chunks.jsonl'); E = jl(d + 'events.jsonl'); print(f'   {h}: pilot from {plname}')
    n0 = np.array([c['n0'] for c in C]); th = np.array([c['t'] for c in C]) - T_REF; mode = np.array([c.get('mode', 'uhf') for c in C])
    trans_hi = np.sort([e['hi'] for e in E if e['ev'] == 'transition'])
    R = lambda n: np.searchsorted(trans_hi, n, 'right')
    drops = set(e['n0'] for e in E if e['ev'] == 'drop' and e['n0'] != 31 * m['CHUNK'])   # 31*CHUNK = detector artefact (cmc5)
    segs = []; cur = None
    for i in range(len(C)):
        if mode[i] != 'uhf' or n0[i] in drops:
            if cur is not None: segs.append(cur); cur = None
            if mode[i] == 'uhf': cur = [i, i]
        else: cur = [i, i] if cur is None else [cur[0], i]
    if cur is not None: segs.append(cur)
    F = jl(d + 'fields.jsonl'); g = np.array([f['g'] for f in F]); far = np.array([f.get('far', 0) for f in F]); rel = np.array([f.get('relock', 0) for f in F])
    _all = jl(cfg['tie']); _sk = [r for r in _all if 'skip' in r]
    print(f"   {h}: tie rows {len(_all)}, SKIPPED {len(_sk)} (before the gate)" + (": " + "; ".join(sorted({r['skip'][:60] for r in _sk})) if _sk else ""))
    ties = sorted([r for r in _all if 'skip' not in r], key=lambda r: r['iref'])
    # tie quality gate (fixed 10-16 after seeing ONLY tie diagnostics, before any closure or TDEV): the four chunks of an
    # epoch must agree to 5 ns about their line, and the full-window phase-vs-frequency residual must be < 0.05 rad.
    bad = [] if '--nogate' in sys.argv else [t for t in ties if max(abs(v) for v in t['chunk_dev_ns']) > 5 or t['rms_rad'] > 0.05]
    print(f"   {h}: tie gate drops {len(bad)}/{len(ties)}: " + ', '.join(f"n0 {t['n0']} (chunks {max(abs(v) for v in t['chunk_dev_ns']):.0f} ns, rms {t['rms_rad']:.2f})" for t in bad))
    ties = [t for t in ties if t not in bad]; ti = np.array([t['iref'] for t in ties]); tau = np.array([t['tau_ns'] for t in ties]) * 1e-9
    Tn = TF * FS; out = []
    for a, b in segs:
        lo = n0[a] + FS; hi = n0[b] + m['CHUNK'] - FS
        if hi - lo < 30 * FS: continue
        sel = (g > lo) & (g < hi) & (far == 0) & (rel == 0); gg = g[sel]
        if gg.size < 500: continue
        npi, ph = PL(lo, hi)
        if npi.size > 1: DEC = float(npi[1] - npi[0])            # raw samples per pilot sample (W below counts pilot samples)
        ph = ph + 2 * np.pi * dmix * npi / FS; xpp = -ph / (2 * np.pi * nom)
        k = np.r_[0, np.cumsum(np.round(np.diff(gg) / Tn))]; xf = (gg - gg[0] - k * Tn) / FS
        xp = np.interp(gg, npi, xpp); r = xf - xp
        th_g = np.interp(gg, n0, th); keep = gate(th_g, r)
        if keep.sum() < 500: print(f'   {h}: segment at n0 {lo:.0f} kept {keep.sum()}/{keep.size} after the gate -- skipped'); continue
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
                   eps_pilot=float(np.polyfit(npi - npi[0], xpp, 1)[0] * FS))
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
        out.append(rec)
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
RES = {}
print('=' * 30, 'CHECKS FIRST', '=' * 30)
for h, cfg in SITES.items():
    m, S, ties = site(h, cfg); FS = m['FS']
    nu, c1, ru, c2, D, L = nu_scan(S)
    print(f"== {h}: {len(S)} UHF segments, {sum(1 for s in S if s['a'] and s['b'])} with both ties; nu = {nu*1e9:+.3f} ppb "
          f"(median |closure| {c1*1e9:.2f} ns; runner-up {ru*1e9:+.3f} ppb at {c2*1e9:.1f} ns)")
    w = wrap(D - nu * L)
    print(f"   CHECK 1 closure (wrapped, after nu): rms {np.sqrt(np.mean(w**2))*1e9:.2f} ns, median|.| {np.median(np.abs(w))*1e9:.2f}, max|.| {np.abs(w).max()*1e9:.1f} ns, n {w.size}; "
          f">5 ns: {(np.abs(w)>5e-9).sum()}")
    e2 = [(s[k]['eps_tie'], s['eps_pilot']) for s in S for k in ('a', 'b') if s[k]]
    e2 = np.array(e2); dd = (e2[:, 0] - e2[:, 1]) * 1e9
    print(f"   CHECK 2 eps_tie - eps_pilot(segment): median {np.median(dd):+.2f} ppb, sd {dd.std():.2f}, MAD-sd {1.4826*np.median(np.abs(dd-np.median(dd))):.2f} ppb (n {dd.size})")
    RES[h] = dict(m=m, S=S, nu=nu, w=w)
print(f"   CHECK 4 nu (PHC-minus-carrier rate) {ORDER[1]} {RES[ORDER[1]]['nu']*1e9:+.3f}  {ORDER[0]} {RES[ORDER[0]]['nu']*1e9:+.3f}  diff {(RES[ORDER[0]]['nu']-RES[ORDER[1]]['nu'])*1e9:+.3f} ppb")
if '--checks-only' in sys.argv: sys.exit()
# ---------------- chain the ties and map every kept field to PHC time ----------------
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
FIELDS = {}
for h, cfg in SITES.items():
    S = RES[h]['S']; nu = RES[h]['nu']; ext = ext_series(cfg['ext'], cfg.get('nstate', False)); _, _, bad = ext
    T = {}; block = 0; blocks = {}; ids = []; tf = []; ef = []; thf = []; blk = []
    prev_b_iref = None
    for s in S:
        if not (s['a'] and s['b']): continue
        a, b = s['a'], s['b']
        if s.get('drop_after'):
            print(f'   {h}: segment at th {s["th"][0]:.0f} ends <60 s before a drop report -- dropped, chain broken'); T.pop(b['iref'], None); continue
        if a['iref'] in T: Ta = T[a['iref']]
        else:
            block += 1
            Ta = a['tau'] + P * np.round((a['th'] - a['tau']) / P)     # absolute to ~ms via host time; the cell is arbitrary per block
            T[a['iref']] = Ta
        dy = b['y'] - a['y']; L = b['s'] - a['s']; w = wrap(b['tau'] - a['tau'] - dy - nu * L)
        if abs(w) > 1e-6:      # a segment holding a sample-loss drop: its sample count is broken; drop it and break the chain
            print(f'   {h}: segment at th {s["th"][0]:.0f} closure {w*1e9:.0f} ns -- dropped'); T.pop(b['iref'], None); continue
        Tb = Ta + dy + nu * L + w
        if b['iref'] in T and abs(T[b['iref']] - Tb) > 1e-12: print('chain conflict', h, b['iref'])
        T[b['iref']] = Tb
        y = s['sf'] - s['xp']
        t_f = y + nu * s['sf'] + (Ta - a['y'] - nu * a['s']) + w * (s['sf'] - a['s']) / L
        ea, eb = e_at(ext, [a['th'], b['th']]); fr = (s['sf'] - a['s']) / L
        e_f = ea + (eb - ea) * fr
        ok = np.ones(t_f.size, bool)
        for x in bad: ok &= np.abs(s['th'] - x) > 60
        tf.append(t_f[ok]); ef.append(e_f[ok]); thf.append(s['th'][ok]); blk.append(np.full(ok.sum(), block))
    tf = np.concatenate(tf); ef = np.concatenate(ef); thf = np.concatenate(thf); blk = np.concatenate(blk)
    # anchor each chain block to host time by the MEDIAN over its fields (a single tie's host time can lag by seconds in a
    # USB stall), in whole comb cells so the fine time is untouched
    for bk in np.unique(blk):
        q = blk == bk; tf[q] += P * np.round(np.median(thf[q] - tf[q]) / P)
    fid = np.round(tf / TF).astype(np.int64)
    FIELDS[h] = dict(tf=tf, ef=ef, th=thf, blk=blk, fid=fid)
    print(f"== {h}: {tf.size} fields mapped, {block} chain block(s); |t_f - host time| median {np.median(np.abs(tf-thf))*1e3:.1f} ms, max {np.abs(tf-thf).max()*1e3:.1f} ms")
# ---------------- pair, align chain blocks by whole cells, de-mean ----------------
A, B = FIELDS[ORDER[0]], FIELDS[ORDER[1]]
common, ia, ib = np.intersect1d(A['fid'], B['fid'], return_indices=True)
Dr = A['tf'][ia] - B['tf'][ib]; Er_e = A['ef'][ia] - B['ef'][ib]; t = 0.5 * (A['th'][ia] + B['th'][ib])
key = A['blk'][ia] * 1000 + B['blk'][ib]; ref = np.median(Dr[key == np.bincount(key).argmax()])
Dal = Dr.copy(); resid = []
for k in np.unique(key):
    q = key == k; sh = np.round((np.median(Dr[q]) - ref) / P); Dal[q] -= sh * P; resid.append(abs(np.median(Dal[q]) - ref))
print(f"== paired {common.size} fields; block pairs {np.unique(key).size}; after whole-cell alignment max |block median - ref| {max(resid)*1e9:.1f} ns")
# PATH-HOP / MIS-PAIR GATE (post-hoc, 10-16, set from de-meaned D percentiles only, before any TDEV of the fixed code):
# ~1-2 % of fields sit at +1.04..+1.15 us (FoB1's second path, 1.031 us, run2) and 0.1 % at ms (mis-paired fields).
# Drop |D - (61-s running median of 1-s medians)| > 500 ns: half the echo delay, ~15x the 60-s scatter.
_o = np.argsort(t); _t = t[_o]; _x = Dal[_o]; _s = np.floor(_t - _t[0]).astype(int)
_ns = _s.max() + 1; _m = np.full(_ns, np.nan)
_srt = np.argsort(_s, kind='stable'); _sb = np.split(_x[_srt], np.where(np.diff(_s[_srt]))[0] + 1); _su = np.unique(_s)
for k_, v_ in zip(_su, _sb): _m[k_] = np.median(v_)
_base = np.array([np.nanmedian(_m[max(0, i - 30):i + 31]) for i in range(_ns)])
_dev = _x - _base[_s]; _keep = np.abs(_dev) < 500e-9
print(f"   path-hop/mis-pair gate drops {(~_keep).sum()} of {_keep.size} paired fields ({(~_keep).mean()*100:.2f} %): "
      f"{((_dev > 500e-9) & (_dev < 2e-6)).sum()} at +0.5..+2 us (second path), {(np.abs(_dev) > 2e-6).sum()} beyond 2 us")
keepmask = np.zeros(Dal.size, bool); keepmask[_o[_keep]] = True
t = t[keepmask]; Dal = Dal[keepmask]; Er_e = Er_e[keepmask]
o = np.argsort(t); t = t[o]; Dd = Dal[o] - np.median(Dal); Ee = (Dal - Er_e)[o]; good = np.isfinite(Ee); Ee = Ee - np.median(Ee[good])
print(f"   E has {(~good).sum()} fields without EXTINT at a tie (dropped from E only)")
if SAVE:   # per-field series for the holdover replay: host time (s, relative to T_REF), E and D de-meaned (s), validity
    np.savez(SAVE, t=t, E=Ee, D=Dd, good=good, t_ref=T_REF, order=np.array(ORDER), note=np.array(
        "tt6 per-field two-site series: E = D - dEXTINT (GNSS time transferred by SoOP minus truth), D raw; both DE-MEANED over "
        "the whole run (the replay must re-estimate the constant from data before each simulated outage); t = host time - t_ref"))
    print(f"   saved {t.size} fields to {SAVE}")
# ---------------- statistics (de-meaned only) ----------------
def per_second(t, x):
    t0 = np.floor(t[0]); i = np.floor(t - t0).astype(int); n = i.max() + 1
    s = np.bincount(i, x, n); c = np.bincount(i, None, n); y = np.where(c >= 20, s / np.maximum(c, 1), np.nan)
    return y
def fill(y, maxgap=30, minlen=100):
    ok = np.isfinite(y); idx = np.arange(y.size); out = []
    # split at gaps > maxgap, interpolate shorter gaps
    br = np.where(np.diff(idx[ok]) > maxgap)[0]
    pieces = np.split(idx[ok], br + 1)
    for pc in pieces:
        if pc.size < minlen: continue
        seg = np.arange(pc[0], pc[-1] + 1); out.append(np.interp(seg, pc, y[pc]))
    return out
NS = [1, 2, 4, 8, 15, 30, 60, 120, 240, 480, 960, 1920, 3840]
for name, x in (('E = D - dEXTINT  [PRIMARY]', Ee[good]), ('D (raw two-site, PHC terms in)', Dd[good])):
    tt_ = t[good]; y = per_second(tt_, x); pcs = fill(y)
    print(f"--- {name}: per-field sd {np.std(x)*1e9:.1f} ns, 1-s sd {np.nanstd(y)*1e9:.1f} ns, {sum(p.size for p in pcs)} s in {len(pcs)} pieces")
    acc = {}
    for pc in pcs:
        for n, (v, k) in tdev(pc, 1.0, NS).items(): acc.setdefault(n, []).append((v ** 2 * k, k))
    for n in NS:
        if n in acc:
            num = sum(a for a, _ in acc[n]); den = sum(b for _, b in acc[n]); print(f"   TDEV({n:5d} s) = {np.sqrt(num/den)*1e9:7.2f} ns   (terms {den})")
    # same-data duty-cycled control: one 2-s window per 30 s
    ph = (tt_ - np.floor(tt_[0])) % 30.0; k = ph < 2.0
    blkid = np.floor((tt_[k] - np.floor(tt_[0])) / 30.0).astype(int); n = blkid.max() + 1
    s = np.bincount(blkid, x[k], n); c = np.bincount(blkid, None, n); y30 = np.where(c >= 40, s / np.maximum(c, 1), np.nan)
    pcs30 = fill(y30, maxgap=2, minlen=20)
    print(f'   duty-cycled series: {np.isfinite(y30).sum()} of {y30.size} 30-s slots filled, {len(pcs30)} pieces')
    acc = {}
    for pc in pcs30:
        for nn, (v, kk) in tdev(pc, 30.0, [1, 2, 4, 8, 16, 32, 64]).items(): acc.setdefault(nn, []).append((v ** 2 * kk, kk))
    print('   duty-cycled control (2 s per 30 s, same fields): ' + '  '.join(f"TDEV({nn*30}s) {np.sqrt(sum(a for a,_ in acc[nn])/sum(b for _,b in acc[nn]))*1e9:.2f}" for nn in sorted(acc)))
