#!/usr/bin/env python3
"""Registration 2026-12-21-rds-pilot-lock, data set 1: P1 and P2 on the kept 26 h track (TimeHat rtl-BBG1, 2.4 MS/s u8, 130 s).
Per capture, every US-grid channel whose median level is >= 10 dB is decoded over the whole capture with the arm's chain;
a station with >= 100 groups in a capture gets pilot_chain blocks every 0.5 s and a chain_summary.  Output: one JSON line per
station-capture.  Sample-count time only (no wms): the lock test is intra-capture.
    track_lock.py WT18 OUT.jsonl"""
import sys, os, glob, json, time
from multiprocessing import Pool
import numpy as np
W = sys.argv[1]; sys.path[:0] = [os.path.join(W, "src", "bbg"), os.path.join(W, "tools")]
import bbgad_rds as A
FS = 2.4e6

def one(fn):
    fc = float(os.path.basename(fn).split("_rds_")[1][:-3]) * 1e6
    u = np.memmap(fn, dtype=np.uint8, mode="r"); n = u.size // 2
    def get(lo, hi):
        v = u[2 * lo: 2 * hi].astype(np.float32); return ((v[0::2] - 127.5) + 1j * (v[1::2] - 127.5)).astype(np.complex64) / np.float32(127.5)
    a = int(0.25 * FS); levels = A.channel_levels(get(a, a + (1 << 20)), FS, fc)
    D = A.decim_for(FS); out = []
    for st, lvl in levels:
        if lvl < 10.0: continue
        t0 = time.time()
        y = A.mix_decimate(lambda lo, hi: get(a + lo, a + hi), n - a, st - fc, FS, D)
        dec = A.decode_rds(y, FS / D); del y
        rec = {"file": os.path.basename(fn), "f_hz": st, "level_db": lvl, "n_groups": len(dec["groups"]),
               "pi": sorted({f"{blk[0]:04X}" for _, blk in dec["groups"]}), "bit_quality": dec["bit_quality"], "pilot_hz": dec["pilot_hz"],
               "pilot_amp_hz": dec["pilot_amp_hz"]}
        if len(dec["groups"]) >= 100:
            fs_ch = dec["fs_ch"]; cen = np.arange(1.0, (n - a) / FS - 1.0, 0.5) * fs_ch
            bl = A.pilot_chain(dec, cen); sm = A.chain_summary(bl, fs_ch, dec["pilot_hz"] / 16)
            rec.update({"summary": sm, "blocks": [None if b is None else {k: round(v, 6) for k, v in b.items()} for b in bl]})
        rec["decode_s"] = round(time.time() - t0, 1); out.append(rec)
        print(f"{rec['file']} {st/1e6:.1f} lvl {lvl:+.1f} groups {rec['n_groups']} " +
              (f"rate {sm['bit_vs_pilot16_ppm']:+.4f} ppm Psi {sm['Psi_mean']:.4f} sd {sm['Psi_sd']:.4f} | line rate {sm['bit_vs_pilot16_ppm_line']:+.3f} Psi {sm['Psi_line_mean']:.3f} sd {sm['Psi_line_sd']:.3f} | rot57 sd {sm['rot57_sd_rad']:.3f} mf_y {sm['mf_y_median']:.3f}"
               if "summary" in rec else "(too few groups)"), flush=True)
    return out

if __name__ == "__main__":
    files = sorted(glob.glob("/exp/survey/rds_track/*.u8"))
    with Pool(5) as P, open(sys.argv[2], "w") as fh:
        for res in P.imap_unordered(one, files):
            for r in res: fh.write(json.dumps(r, default=float) + "\n")
            fh.flush()
