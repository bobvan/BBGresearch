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


import ttcore
from ttcore import pilot_loader, jl, wrap, gate, site, nu_scan, tdev, ext_series, e_at, chain_step, field_times
ttcore.T_REF = T_REF; ttcore.NOGATE = '--nogate' in sys.argv
T_END = {}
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
FIELDS = {}
for h, cfg in SITES.items():
    S = RES[h]['S']; nu = RES[h]['nu']; ext = ext_series(cfg['ext'], cfg.get('nstate', False)); _, _, bad = ext
    T = {}; block = 0; blocks = {}; ids = []; tf = []; ef = []; thf = []; blk = []
    prev_b_iref = None
    for s in S:
        if not (s['a'] and s['b']): continue
        a, b = s['a'], s['b']
        st, Ta, w, nb = chain_step(T, s, nu, h)
        if nb: block += 1
        if st != 'ok': continue
        t_f = field_times(s, Ta, w, nu); L = b['s'] - a['s']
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
