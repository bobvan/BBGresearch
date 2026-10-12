#!/usr/bin/env python3
# Versioned from the run11 analysis 2026-10-04; archive paths are the run11 ones (edit SETS for another run).
"""Per-field PN511 arrival extraction for a set of nightscan raws.

For each (host, dongle) scan.jsonl, every 'cap' record whose label is in CHANNELS and has a raw on disk is
correlated with the Field Sync reference; the walk from pn511_core.score is reproduced, but the per-field
sample index and sigma are KEPT (score() reduces them to a jitter).  Output: one JSON row per capture.
Arrival of field k:  t_host + idx_k / rate   -- t_host is time.time() stamped BEFORE the capture, so this
carries the USB start latency; that latency is what the night-long fit will measure.
"""
import os, sys, json, numpy as np
sys.path.insert(0, '/home/bob/git/BBGresearch-survey/tools')
import pn511_core as P
A = '/home/bob/survey_night_archive/'
SETS = [('FoB0', 'NANO1', A+'madhat/run11/NANO1/'),
        ('FoB1', 'BBG0',  A+'newhat/run11/BBG0/'),
        ('FoB1', 'NESDR1',A+'newhat/run11/NESDR1/')]
CHANNELS = {f'ATSC ch{n}' for n in (19, 22, 23, 24, 25, 33, 34, 35)}
out = open(sys.argv[1], 'a'); done = set()
try:
    for l in open(sys.argv[1]):
        r = json.loads(l); done.add((r['dongle'], r['cyc'], r['label']))
except FileNotFoundError: pass
refs = {}
def walk(c, R):
    mag = np.abs(c); med = np.median(mag); mad = np.median(np.abs(mag-med))*1.4826
    step = P.FIELD_T*R; k0 = int(np.argmax(mag)); j = -int(k0//step); idx=[]; sn=[]; fi=[]
    while True:
        c0 = k0 + j*step
        if c0 < 2: j += 1; continue
        if c0 > mag.size-3: break
        lo, hi = max(int(c0-0.25*step),1), min(int(c0+0.25*step), mag.size-2)
        kk = lo + int(np.argmax(mag[lo:hi]))
        # 3-point parabolic refinement of the peak position on |c|
        y0,y1,y2 = mag[kk-1], mag[kk], mag[kk+1]; den = (y0-2*y1+y2)
        frac = 0.5*(y0-y2)/den if den != 0 else 0.0
        idx.append(kk+float(frac)); sn.append(float((mag[kk]-med)/(mad+1e-12))); fi.append(j); j += 1
    return idx, sn, fi
for site, dongle, d in SETS:
    for l in open(d+'scan.jsonl'):
        r = json.loads(l)
        if r.get('kind') != 'cap' or r.get('label') not in CHANNELS or not r.get('raw'): continue
        key = (dongle, r['cyc'], r['label'])
        if key in done or not os.path.exists(d+r['raw']): continue
        n = int(r['label'].split('ch')[1]); R = float(r['rate_hz']); lo = float(r['fc_hz'])
        pilot = P.channel_edge(n) + 309440.559
        rk = (R, lo, pilot)
        if rk not in refs:
            off = lo - pilot; half = 0.45*R
            refs[rk] = P.reference(R, lo, pilot, [(off-half, off+half)])
        buf = np.fromfile(d+r['raw'], dtype=np.uint8)
        x = ((buf[0::2].astype(np.float32)-127.5)/127.5 + 1j*(buf[1::2].astype(np.float32)-127.5)/127.5).astype(np.complex128)
        idx, sn, fi = walk(P.correlate(x, refs[rk]), R)
        row = dict(site=site, dongle=dongle, cyc=r['cyc'], label=r['label'], ch=n, t_host=r['t'], rate=R, lo=lo,
                   n=int(x.size), adc_peak=r.get('adc_peak'), gain_db=r.get('gain_db'),
                   idx=[round(v,3) for v in idx], sn=[round(v,2) for v in sn], fi=fi)
        out.write(json.dumps(row)+'\n'); out.flush()
        print(dongle, r['cyc'], r['label'], f"best {max(sn):.1f}σ  n_over8 {sum(s>8 for s in sn)}/{len(sn)}", flush=True)
